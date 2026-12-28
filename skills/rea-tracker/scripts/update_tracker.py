#!/usr/bin/env python3
"""Atomic, flock-protected updater for EMBEDDED_PROGRESS in *_RE_Learning_Tracker.html."""

from __future__ import annotations

import argparse
from datetime import datetime
import fcntl
import json
import os
from pathlib import Path
import re
import sys
import tempfile

VALID_UNIT_RE = re.compile(r"^U([0-9]{2,3})$")
START_MARKER = "// === AUTO_PROGRESS_START ==="
END_MARKER = "// === AUTO_PROGRESS_END ==="
BLOCK_RE = re.compile(
    r"(// === AUTO_PROGRESS_START ===\s*\n)(const EMBEDDED_PROGRESS = )(\{.*?\})(;\s*\n// === AUTO_PROGRESS_END ===)",
    re.DOTALL,
)
TRACKER_GLOB = "*_RE_Learning_Tracker.html"
GATE_WEIGHTS = {
    "L1": 20,
    "L2": 20,
    "L3": 30,
    "L4": 20,
    "L5": 10,
}
ALL_GATES = tuple(GATE_WEIGHTS.keys())


def discover_tracker() -> Path:
    """Locate a single *_RE_Learning_Tracker.html across common relative roots."""
    candidates: list[Path] = []
    seen: set[Path] = set()
    search_dirs = [
        Path(__file__).resolve().parent.parent,
        Path.cwd(),
        Path.cwd().parent,
    ]
    for directory in search_dirs:
        if not directory.is_dir():
            continue
        for match in sorted(directory.glob(TRACKER_GLOB)):
            resolved = match.resolve()
            if resolved not in seen and resolved.is_file():
                seen.add(resolved)
                candidates.append(resolved)
        if candidates:
            break

    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) == 0:
        raise FileNotFoundError(
            f"No '{TRACKER_GLOB}' found relative to script or CWD. Pass --tracker <path>."
        )
    listed = ", ".join(str(p) for p in candidates)
    raise RuntimeError(
        f"Multiple '{TRACKER_GLOB}' files found ({listed}). Pass --tracker <path> explicitly."
    )


def parse_gate_list(raw: str | None, flag_name: str) -> list[str]:
    if not raw:
        return []
    gates: list[str] = []
    for item in raw.split(","):
        g = item.strip().upper()
        if not g:
            continue
        if g not in GATE_WEIGHTS:
            raise ValueError(f"Invalid gate '{g}' in {flag_name}. Allowed: {', '.join(ALL_GATES)}")
        if g not in gates:
            gates.append(g)
    return gates


def extract_unit_objects(units_array_src: str) -> list[str]:
    """Split a JS array literal body into top-level '{ ... }' object substrings."""
    objects: list[str] = []
    depth = 0
    start: int | None = None
    in_str: str | None = None
    escaped = False

    for i, ch in enumerate(units_array_src):
        if in_str is not None:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == in_str:
                in_str = None
            continue
        if ch in ('"', "'", "`"):
            in_str = ch
            continue
        if ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0 and start is not None:
                objects.append(units_array_src[start : i + 1])
                start = None
    return objects


def parse_unit_weights(html: str, fallback_ids: list[str]) -> dict[str, int]:
    """Parse unit weights from `const UNITS = [...]` in the tracker HTML."""
    weights: dict[str, int] = {}
    m = re.search(r"const\s+UNITS\s*=\s*\[(.*?)\];\s*(?:\n|$)", html, re.DOTALL)
    if m:
        for obj_src in extract_unit_objects(m.group(1)):
            id_match = re.search(r'\bid\s*:\s*["\'](U\d{2,3})["\']', obj_src)
            w_match = re.search(r"\bweight\s*:\s*(\d+(?:\.\d+)?)", obj_src)
            if id_match and w_match:
                weights[id_match.group(1)] = int(round(float(w_match.group(1))))

    if weights:
        return weights

    print(
        "WARNING: Could not parse unit weights from `const UNITS = [...]`; "
        "falling back to equal weight 1 per known unit.",
        file=sys.stderr,
    )
    return {uid: 1 for uid in sorted(set(fallback_ids))}


def compute_unit_pct(checks: dict[str, bool]) -> int:
    return sum(pct for gate, pct in GATE_WEIGHTS.items() if checks.get(gate))


def compute_global_pct(all_checks: dict[str, dict[str, bool]], unit_weights: dict[str, int]) -> float:
    total_w = sum(unit_weights.values())
    if total_w == 0:
        return 0.0
    weighted = 0.0
    for uid, w in unit_weights.items():
        pct = compute_unit_pct(all_checks.get(uid, {}))
        weighted += w * (pct / 100.0)
    return (weighted / total_w) * 100.0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Update EMBEDDED_PROGRESS in *_RE_Learning_Tracker.html atomically."
    )
    parser.add_argument(
        "--tracker",
        default=None,
        help="Path to tracker HTML file (auto-discovers *_RE_Learning_Tracker.html if omitted).",
    )
    parser.add_argument("--unit", required=True, help="Unit ID (e.g. U01..U99 or U001..U999).")
    parser.add_argument("--gates", default=None, help="Comma-separated gates to mark true (e.g. L1,L2,L3).")
    parser.add_argument("--uncheck-gates", default=None, help="Comma-separated gates to mark false.")
    parser.add_argument("--note", default=None, help="Replace note text for the unit.")
    parser.add_argument("--append-note", default=None, help="Append a line to the unit note (idempotent).")
    args = parser.parse_args()

    unit = args.unit.strip().upper()
    if not VALID_UNIT_RE.match(unit):
        print(f"ERROR: Invalid unit ID '{args.unit}'. Expected U00..U999.", file=sys.stderr)
        return 2

    if args.note is not None and args.append_note is not None:
        print("ERROR: Use either --note or --append-note, not both.", file=sys.stderr)
        return 2

    try:
        gates_on = parse_gate_list(args.gates, "--gates")
        gates_off = parse_gate_list(args.uncheck_gates, "--uncheck-gates")
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    overlap = set(gates_on) & set(gates_off)
    if overlap:
        print(f"ERROR: Gates specified in both --gates and --uncheck-gates: {sorted(overlap)}", file=sys.stderr)
        return 2

    if args.tracker:
        tracker_path = Path(args.tracker).resolve()
    else:
        try:
            tracker_path = discover_tracker()
        except (FileNotFoundError, RuntimeError) as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

    if not tracker_path.is_file():
        print(f"ERROR: Tracker file not found: {tracker_path}", file=sys.stderr)
        return 1

    lock_path = tracker_path.with_name(f"{tracker_path.name}.lock")
    with open(lock_path, "a+", encoding="utf-8") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            html = tracker_path.read_text(encoding="utf-8")
            match = BLOCK_RE.search(html)
            if not match:
                print(
                    f"ERROR: Could not find {START_MARKER} ... {END_MARKER} block in {tracker_path}",
                    file=sys.stderr,
                )
                return 1

            data = json.loads(match.group(3))
            if not isinstance(data, dict):
                print("ERROR: EMBEDDED_PROGRESS must be a JSON object.", file=sys.stderr)
                return 1

            checks_map = data.setdefault("checks", {})
            notes_map = data.setdefault("notes", {})
            unit_checks = checks_map.get(unit, {})
            if not isinstance(unit_checks, dict):
                unit_checks = {}

            normalized_checks = {g: bool(unit_checks.get(g, False)) for g in ALL_GATES}
            for g in gates_on:
                normalized_checks[g] = True
            for g in gates_off:
                normalized_checks[g] = False
            checks_map[unit] = normalized_checks

            if args.note is not None:
                notes_map[unit] = args.note
            elif args.append_note is not None:
                line = args.append_note.strip()
                if line:
                    existing = str(notes_map.get(unit, "") or "")
                    existing_lines = existing.splitlines()
                    if line not in existing_lines:
                        notes_map[unit] = f"{existing}\n{line}".strip() if existing.strip() else line

            data["checks"] = dict(sorted(checks_map.items()))
            data["notes"] = dict(sorted(notes_map.items()))
            data["updatedAt"] = datetime.now().astimezone().isoformat(timespec="seconds")

            rendered_json = json.dumps(data, indent=2, ensure_ascii=False)
            new_block = f"{START_MARKER}\nconst EMBEDDED_PROGRESS = {rendered_json};\n{END_MARKER}"
            new_html = html[: match.start()] + new_block + html[match.end() :]

            existing_mode = tracker_path.stat().st_mode & 0o777
            fd, tmp_name = tempfile.mkstemp(
                prefix=f".{tracker_path.name}.",
                suffix=".tmp",
                dir=str(tracker_path.parent),
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as tmp_f:
                    tmp_f.write(new_html)
                    tmp_f.flush()
                    os.fsync(tmp_f.fileno())
                os.chmod(tmp_name, existing_mode)
                os.replace(tmp_name, tracker_path)
            except Exception:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
                raise

            unit_weights = parse_unit_weights(new_html, list(data["checks"].keys()))
            unit_pct = compute_unit_pct(normalized_checks)
            global_pct = compute_global_pct(data["checks"], unit_weights)
            gate_status = ", ".join(f"{g}={'true' if normalized_checks[g] else 'false'}" for g in ALL_GATES)
            done_units = sum(1 for uid in unit_weights if compute_unit_pct(data["checks"].get(uid, {})) == 100)
            print(
                f"UPDATED {tracker_path.name} @ {data['updatedAt']}\n"
                f"Unit {unit}: {unit_pct}% ({gate_status})\n"
                f"Global Mastery: {global_pct:.1f}% ({done_units}/{len(unit_weights)} units 100%)"
            )
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
