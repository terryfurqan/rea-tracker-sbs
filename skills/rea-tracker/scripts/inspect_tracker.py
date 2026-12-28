#!/usr/bin/env python3
"""Read-only inspector for *_RE_Learning_Tracker.html and re-study-notes/ state."""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any

TRACKER_GLOB = "*_RE_Learning_Tracker.html"
GATE_WEIGHTS = {"L1": 20, "L2": 20, "L3": 30, "L4": 20, "L5": 10}
ALL_GATES = ("L1", "L2", "L3", "L4", "L5")
PRIO_RANK = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}

AUTO_PROGRESS_RE = re.compile(
    r"// === AUTO_PROGRESS_START ===\s*\nconst EMBEDDED_PROGRESS = (\{.*?\});\s*\n// === AUTO_PROGRESS_END ===",
    re.DOTALL,
)
CHECKLIST_RE = re.compile(
    r"^\s*[-*]\s*\[(x|X| )\]\s*(?:\*\*)?(L[1-5])(?:\*\*)?\b",
    re.MULTILINE,
)


def discover_tracker(workspace: Path, explicit: str | None) -> Path:
    if explicit:
        p = Path(explicit).expanduser().resolve()
        if not p.is_file():
            raise FileNotFoundError(f"Tracker file not found: {p}")
        return p
    matches = sorted(workspace.glob(TRACKER_GLOB))
    if len(matches) == 1:
        return matches[0].resolve()
    if len(matches) == 0:
        raise FileNotFoundError(
            f"No '{TRACKER_GLOB}' found in {workspace}. Pass --tracker <path>."
        )
    listed = ", ".join(m.name for m in matches)
    raise RuntimeError(
        f"Multiple tracker files found in {workspace} ({listed}). Pass --tracker <path>."
    )


def extract_script_blocks(html: str) -> str:
    scripts = re.findall(r"<script\b[^>]*>(.*?)</script>", html, re.DOTALL | re.IGNORECASE)
    return "\n".join(scripts)


def _extract_balanced_const(script_js: str, name: str) -> str | None:
    """Extract a complete `const <name> = <literal>;` statement safely."""
    m = re.search(rf"\bconst\s+{re.escape(name)}\s*=\s*", script_js)
    if not m:
        return None
    i = m.end()
    n = len(script_js)
    while i < n and script_js[i].isspace():
        i += 1
    if i >= n:
        return None

    # Simple string literal
    if script_js[i] in ('"', "'"):
        q = script_js[i]
        j = i + 1
        while j < n:
            if script_js[j] == "\\":
                j += 2
                continue
            if script_js[j] == q:
                return script_js[m.start() : j + 1] + ";"
            j += 1
        return None

    # Array or object literal
    if script_js[i] in ("[", "{"):
        stack: list[str] = [script_js[i]]
        pairs = {"[": "]", "{": "}"}
        j = i + 1
        in_str: str | None = None
        while j < n:
            ch = script_js[j]
            if in_str is not None:
                if ch == "\\":
                    j += 2
                    continue
                if ch == in_str:
                    in_str = None
                j += 1
                continue
            # Skip single-line and block comments
            if ch == "/" and j + 1 < n and script_js[j + 1] == "/":
                nl = script_js.find("\n", j + 2)
                j = n if nl == -1 else nl + 1
                continue
            if ch == "/" and j + 1 < n and script_js[j + 1] == "*":
                end_c = script_js.find("*/", j + 2)
                j = n if end_c == -1 else end_c + 2
                continue
            if ch in ('"', "'", "`"):
                in_str = ch
                j += 1
                continue
            if ch in ("[", "{"):
                stack.append(ch)
            elif ch in ("]", "}"):
                if not stack or pairs[stack[-1]] != ch:
                    return None
                stack.pop()
                if not stack:
                    return script_js[m.start() : j + 1] + ";"
            j += 1
        return None

    return None


def parse_with_node(script_js: str) -> dict[str, Any] | None:
    node_bin = shutil.which("node")
    if not node_bin:
        return None

    const_names = (
        "APP_INITIALS",
        "WORKSPACE_ROOT",
        "BASE_PATH",
        "NOTES_DIR",
        "EVIDENCE_DIR",
        "README_TEMPLATE",
        "TRACKER_HTML",
        "TRACKER_UPDATER",
        "SKILL_PATH",
        "SKILL_NATIVE_REF",
        "REA_CLI",
        "HOPPER_BIN",
        "GHIDRA_DIR",
        "JDK21_HOME",
        "GHIDRA_CACHE_DIR",
        "LAYERS",
        "GATE_META",
        "UNITS",
        "SPLIT_A_CONFIG",
        "EMBEDDED_PROGRESS",
    )
    extracted_stmts = [
        stmt for name in const_names if (stmt := _extract_balanced_const(script_js, name)) is not None
    ]
    if not extracted_stmts:
        return None
    head_js = "\n".join(extracted_stmts)

    driver = r"""
const fs = require("fs");
const src = fs.readFileSync(0, "utf8");
const wrapped = src + `
;return {
  constants: {
    APP_INITIALS: typeof APP_INITIALS !== "undefined" ? APP_INITIALS : null,
    WORKSPACE_ROOT: typeof WORKSPACE_ROOT !== "undefined" ? WORKSPACE_ROOT : null,
    BASE_PATH: typeof BASE_PATH !== "undefined" ? BASE_PATH : null,
    NOTES_DIR: typeof NOTES_DIR !== "undefined" ? NOTES_DIR : null,
    EVIDENCE_DIR: typeof EVIDENCE_DIR !== "undefined" ? EVIDENCE_DIR : null,
    README_TEMPLATE: typeof README_TEMPLATE !== "undefined" ? README_TEMPLATE : null,
    TRACKER_HTML: typeof TRACKER_HTML !== "undefined" ? TRACKER_HTML : null,
    TRACKER_UPDATER: typeof TRACKER_UPDATER !== "undefined" ? TRACKER_UPDATER : null,
    SKILL_PATH: typeof SKILL_PATH !== "undefined" ? SKILL_PATH : null,
    SKILL_NATIVE_REF: typeof SKILL_NATIVE_REF !== "undefined" ? SKILL_NATIVE_REF : null,
    REA_CLI: typeof REA_CLI !== "undefined" ? REA_CLI : null,
    HOPPER_BIN: typeof HOPPER_BIN !== "undefined" ? HOPPER_BIN : null,
    GHIDRA_DIR: typeof GHIDRA_DIR !== "undefined" ? GHIDRA_DIR : null,
    JDK21_HOME: typeof JDK21_HOME !== "undefined" ? JDK21_HOME : null,
    GHIDRA_CACHE_DIR: typeof GHIDRA_CACHE_DIR !== "undefined" ? GHIDRA_CACHE_DIR : null
  },
  layers: typeof LAYERS !== "undefined" ? LAYERS : [],
  gateMeta: typeof GATE_META !== "undefined" ? GATE_META : [],
  units: typeof UNITS !== "undefined" ? UNITS : [],
  splitConfig: typeof SPLIT_A_CONFIG !== "undefined" ? SPLIT_A_CONFIG : {},
  embeddedProgress: typeof EMBEDDED_PROGRESS !== "undefined" ? EMBEDDED_PROGRESS : { updatedAt: null, checks: {}, notes: {} }
};`;
try {
  const fn = new Function(wrapped);
  const out = fn();
  process.stdout.write(JSON.stringify(out));
} catch (err) {
  process.stderr.write(String(err && err.stack ? err.stack : err));
  process.exit(1);
}
"""
    proc = subprocess.run(
        [node_bin, "-e", driver],
        input=head_js,
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        return None
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        return None


def _extract_js_objects(array_src: str) -> list[str]:
    objects: list[str] = []
    depth = 0
    start: int | None = None
    in_str: str | None = None
    escaped = False
    for i, ch in enumerate(array_src):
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
                objects.append(array_src[start : i + 1])
                start = None
    return objects


def _parse_str_field(src: str, key: str) -> str | None:
    m = re.search(rf'\b{re.escape(key)}\s*:\s*"((?:\\.|[^"\\])*)"', src)
    if m:
        try:
            return json.loads(f'"{m.group(1)}"')
        except json.JSONDecodeError:
            return m.group(1).replace('\\"', '"').replace("\\n", "\n")
    m = re.search(rf"\b{re.escape(key)}\s*:\s*'((?:\\.|[^'\\])*)'", src)
    if m:
        return m.group(1).replace("\\'", "'").replace("\\n", "\n")
    return None


def _parse_str_array(src: str, key: str) -> list[str]:
    m = re.search(rf"\b{re.escape(key)}\s*:\s*\[(.*?)\]", src, re.DOTALL)
    if not m:
        return []
    return re.findall(r'"((?:\\.|[^"\\])*)"', m.group(1))


def parse_with_python_fallback(html: str, script_js: str) -> dict[str, Any]:
    constants: dict[str, str | None] = {}
    for name in (
        "APP_INITIALS",
        "WORKSPACE_ROOT",
        "BASE_PATH",
        "NOTES_DIR",
        "EVIDENCE_DIR",
        "README_TEMPLATE",
        "TRACKER_HTML",
        "TRACKER_UPDATER",
        "SKILL_PATH",
        "SKILL_NATIVE_REF",
        "REA_CLI",
        "HOPPER_BIN",
        "GHIDRA_DIR",
        "JDK21_HOME",
        "GHIDRA_CACHE_DIR",
    ):
        m = re.search(rf'const\s+{name}\s*=\s*"((?:\\.|[^"\\])*)"\s*;', script_js)
        constants[name] = m.group(1) if m else None

    layers: list[dict[str, Any]] = []
    lm = re.search(r"const\s+LAYERS\s*=\s*\[(.*?)\];", script_js, re.DOTALL)
    if lm:
        for obj in _extract_js_objects(lm.group(1)):
            lid = re.search(r"\bid\s*:\s*(\d+)", obj)
            lw = re.search(r"\bweight\s*:\s*(\d+)", obj)
            lname = _parse_str_field(obj, "name")
            if lid and lw and lname:
                layers.append(
                    {
                        "id": int(lid.group(1)),
                        "name": lname,
                        "weight": int(lw.group(1)),
                        "desc": _parse_str_field(obj, "desc") or "",
                        "bins": _parse_str_field(obj, "bins") or "",
                    }
                )

    units: list[dict[str, Any]] = []
    um = re.search(r"const\s+UNITS\s*=\s*\[(.*?)\];\s*(?:\n|$)", script_js, re.DOTALL)
    if um:
        for obj in _extract_js_objects(um.group(1)):
            uid = _parse_str_field(obj, "id")
            if not uid:
                continue
            ulayer = re.search(r"\blayer\s*:\s*(\d+)", obj)
            uw = re.search(r"\bweight\s*:\s*(\d+)", obj)
            units.append(
                {
                    "id": uid,
                    "slug": _parse_str_field(obj, "slug") or "",
                    "layer": int(ulayer.group(1)) if ulayer else 0,
                    "weight": int(uw.group(1)) if uw else 0,
                    "prio": _parse_str_field(obj, "prio") or "P2",
                    "deps": _parse_str_array(obj, "deps"),
                    "title": _parse_str_field(obj, "title") or "",
                    "bins": _parse_str_array(obj, "bins"),
                    "binFiles": _parse_str_array(obj, "binFiles"),
                    "extraPaths": _parse_str_array(obj, "extraPaths"),
                    "docs": _parse_str_array(obj, "docs"),
                    "anchors": _parse_str_array(obj, "anchors"),
                    "focus": _parse_str_field(obj, "focus") or "",
                    "edgeFocus": _parse_str_field(obj, "edgeFocus") or "",
                }
            )

    prog_m = AUTO_PROGRESS_RE.search(html)
    embedded = json.loads(prog_m.group(1)) if prog_m else {"updatedAt": None, "checks": {}, "notes": {}}

    return {
        "constants": constants,
        "layers": layers,
        "gateMeta": [],
        "units": units,
        "splitConfig": {},
        "embeddedProgress": embedded,
        "_parser": "python-fallback",
    }


def validate_dag(units: list[dict[str, Any]]) -> dict[str, Any]:
    ids = {u["id"] for u in units}
    total_weight = sum(int(u.get("weight", 0)) for u in units)
    missing_deps: list[str] = []
    graph: dict[str, list[str]] = {}
    for u in units:
        deps = list(u.get("deps") or [])
        graph[u["id"]] = deps
        for d in deps:
            if d not in ids:
                missing_deps.append(f"{u['id']}->{d}")

    # Cycle detection via DFS coloring: 0=unvisited, 1=visiting, 2=done
    color: dict[str, int] = {uid: 0 for uid in ids}
    cycles: list[str] = []

    def dfs(node: str, stack: list[str]) -> None:
        color[node] = 1
        for nxt in graph.get(node, []):
            if nxt not in color:
                continue
            if color[nxt] == 1:
                idx = stack.index(nxt) if nxt in stack else 0
                cycles.append("->".join(stack[idx:] + [nxt]))
            elif color[nxt] == 0:
                dfs(nxt, stack + [nxt])
        color[node] = 2

    for uid in sorted(ids):
        if color[uid] == 0:
            dfs(uid, [uid])

    return {
        "unit_count": len(units),
        "total_weight": total_weight,
        "weight_ok": total_weight == 100,
        "missing_deps": missing_deps,
        "cycles": cycles,
        "valid": (total_weight == 100 and not missing_deps and not cycles),
    }


def binary_stem(rel_path: str) -> str:
    return Path(rel_path).name.rsplit(".", 1)[0]


def parse_md_gates(md_path: Path) -> list[str]:
    try:
        txt = md_path.read_text(encoding="utf-8")
    except OSError:
        return []
    found: set[str] = set()
    for state, gate in CHECKLIST_RE.findall(txt):
        if state.lower() == "x":
            found.add(gate)
    return [g for g in ALL_GATES if g in found]


def compute_transitive_unlocks(units: list[dict[str, Any]], unit_pct: dict[str, int]) -> dict[str, int]:
    rev: dict[str, list[str]] = defaultdict(list)
    for u in units:
        for d in u.get("deps") or []:
            rev[d].append(u["id"])

    unlock_counts: dict[str, int] = {}
    for u in units:
        uid = u["id"]
        visited: set[str] = set()
        stack = list(rev.get(uid, []))
        while stack:
            cur = stack.pop()
            if cur in visited:
                continue
            visited.add(cur)
            stack.extend(rev.get(cur, []))
        # Count downstream units not yet at L3 (70%)
        unlock_counts[uid] = sum(1 for d in visited if unit_pct.get(d, 0) < 70)
    return unlock_counts


def inspect_workspace(workspace: Path, tracker_path: Path) -> dict[str, Any]:
    html = tracker_path.read_text(encoding="utf-8")
    script_js = extract_script_blocks(html)
    parsed = parse_with_node(script_js)
    parser_used = "node"
    if parsed is None:
        parsed = parse_with_python_fallback(html, script_js)
        parser_used = "python-fallback"

    constants = parsed.get("constants") or {}
    layers_raw = parsed.get("layers") or []
    units = parsed.get("units") or []
    split_config = parsed.get("splitConfig") or {}
    embedded = parsed.get("embeddedProgress") or {"updatedAt": None, "checks": {}, "notes": {}}
    checks_map = embedded.get("checks") or {}
    notes_map = embedded.get("notes") or {}

    notes_dir = Path(constants["NOTES_DIR"]) if constants.get("NOTES_DIR") else workspace / "re-study-notes"
    evidence_dir = Path(constants["EVIDENCE_DIR"]) if constants.get("EVIDENCE_DIR") else notes_dir / "evidence"
    cache_dir = Path(constants["GHIDRA_CACHE_DIR"]) if constants.get("GHIDRA_CACHE_DIR") else notes_dir / ".ghidra-cache"

    # Discover Ghidra caches
    cached_stems: dict[str, dict[str, Any]] = {}
    if cache_dir.is_dir():
        for entry in sorted(cache_dir.iterdir()):
            if not entry.is_dir():
                continue
            gprs = list(entry.glob("*.gpr"))
            cached_stems[entry.name] = {
                "path": str(entry),
                "gpr_count": len(gprs),
                "mtime": datetime.fromtimestamp(entry.stat().st_mtime).isoformat(timespec="seconds"),
            }

    # Leftover /tmp/ghidra_* dirs
    tmp_dirs: list[str] = []
    tmp_root = Path("/tmp")
    if tmp_root.is_dir():
        for p in sorted(tmp_root.glob("ghidra_work_*")):
            tmp_dirs.append(str(p))
        for p in sorted(tmp_root.glob("ghidra_init_*")):
            tmp_dirs.append(str(p))

    dag = validate_dag(units)

    # First pass: compute unit percentages
    unit_pct: dict[str, int] = {}
    for u in units:
        chk = checks_map.get(u["id"]) or {}
        unit_pct[u["id"]] = sum(GATE_WEIGHTS[g] for g in ALL_GATES if chk.get(g))

    unlocks = compute_transitive_unlocks(units, unit_pct)

    layers: dict[int, dict[str, Any]] = {}
    for lr in layers_raw:
        layers[int(lr["id"])] = {
            "id": int(lr["id"]),
            "name": lr["name"],
            "weight": int(lr["weight"]),
            "earned": 0.0,
            "units": [],
        }

    unit_reports: list[dict[str, Any]] = []
    drift_items: list[dict[str, Any]] = []
    anomalies: list[str] = []
    total_global = 0.0
    started = 0
    l3_reached = 0
    done_100 = 0

    for u in units:
        uid = u["id"]
        chk = checks_map.get(uid) or {}
        gates_done = [g for g in ALL_GATES if chk.get(g)]
        pct = unit_pct[uid]
        w = int(u.get("weight", 0))
        contrib = w * (pct / 100.0)
        total_global += contrib
        if pct > 0:
            started += 1
        if chk.get("L3"):
            l3_reached += 1
        if pct == 100:
            done_100 += 1

        deps = list(u.get("deps") or [])
        blocking_deps = [d for d in deps if unit_pct.get(d, 0) < 70]
        deps_ok = len(blocking_deps) == 0

        next_part: str | None = None
        if uid in split_config and not chk.get("L3"):
            if chk.get("L1") and chk.get("L2"):
                next_part = "A2"
            else:
                next_part = "A1"

        if pct == 100:
            status = "DONE-100"
        elif pct >= 70:
            status = "DONE-L3"
        elif pct > 0:
            status = "IN-PROG"
        elif deps_ok:
            status = "READY"
        else:
            status = f"WAIT({','.join(blocking_deps)})"

        md_path = notes_dir / f"{uid}_{u.get('slug', '')}.md"
        ev_path = evidence_dir / f"{uid}_evidence.json"
        md_exists = md_path.is_file()
        ev_exists = ev_path.is_file()
        md_size = md_path.stat().st_size if md_exists else 0
        ev_size = ev_path.stat().st_size if ev_exists else 0

        if ev_exists and ev_size < 1024:
            anomalies.append(f"{ev_path.name} is unusually small ({ev_size} B)")
        if md_exists and not ev_exists:
            anomalies.append(f"{md_path.name} exists without matching {ev_path.name}")

        md_gates = parse_md_gates(md_path) if md_exists else []
        missing_in_tracker = [g for g in md_gates if g not in gates_done]
        if missing_in_tracker:
            drift_items.append(
                {
                    "unit": uid,
                    "md_path": str(md_path),
                    "md_gates": md_gates,
                    "tracker_gates": gates_done,
                    "missing_in_tracker": missing_in_tracker,
                }
            )

        bin_files = list(u.get("binFiles") or [])
        cache_status: dict[str, str] = {}
        uncached_stems: list[str] = []
        for bf in bin_files:
            stem = binary_stem(bf)
            if stem in cached_stems and cached_stems[stem]["gpr_count"] > 0:
                cache_status[bf] = "CACHED"
            else:
                cache_status[bf] = f"UNCACHED:{stem}"
                if stem not in uncached_stems:
                    uncached_stems.append(stem)

        rep = {
            "id": uid,
            "slug": u.get("slug", ""),
            "title": u.get("title", ""),
            "layer": int(u.get("layer", 0)),
            "weight": w,
            "prio": u.get("prio", "P2"),
            "deps": deps,
            "blocking_deps": blocking_deps,
            "pct": pct,
            "contrib": round(contrib, 2),
            "gates": gates_done,
            "status": status,
            "next_part": next_part,
            "unlocks_count": unlocks.get(uid, 0),
            "md_exists": md_exists,
            "md_size": md_size,
            "md_path": str(md_path),
            "ev_exists": ev_exists,
            "ev_size": ev_size,
            "ev_path": str(ev_path),
            "note": notes_map.get(uid, ""),
            "binFiles": bin_files,
            "cache_status": cache_status,
            "uncached_stems": uncached_stems,
            "all_cached": len(uncached_stems) == 0,
        }
        unit_reports.append(rep)
        if rep["layer"] in layers:
            layers[rep["layer"]]["earned"] += contrib
            layers[rep["layer"]]["units"].append(rep)

    # Recommend optimal next Single-Agent Sequential Loop batch (2-3 units)
    recommendation = build_recommendation(unit_reports)

    return {
        "workspace": str(workspace),
        "tracker_path": str(tracker_path),
        "parser": parser_used,
        "updatedAt": embedded.get("updatedAt"),
        "constants": constants,
        "dag": dag,
        "summary": {
            "global_mastery_pct": round(total_global, 2),
            "total_units": len(units),
            "started": started,
            "l3_reached": l3_reached,
            "done_100": done_100,
            "cached_projects": len(cached_stems),
            "milestone": (
                "COMPLETE"
                if done_100 == len(units) and len(units) > 0
                else ("MILESTONE_2_PROMPT_B" if l3_reached == len(units) and len(units) > 0 else "MILESTONE_1_L1_L3")
            ),
        },
        "layers": [layers[k] for k in sorted(layers)],
        "units": unit_reports,
        "drift": drift_items,
        "anomalies": anomalies,
        "caches": cached_stems,
        "tmp_ghidra_dirs": tmp_dirs,
        "recommendation": recommendation,
        "_raw_units": units,
        "_split_config": split_config,
    }


def build_recommendation(unit_reports: list[dict[str, Any]], max_batch: int = 3) -> dict[str, Any]:
    need_l3 = [u for u in unit_reports if u["pct"] < 70]
    if not unit_reports:
        return {"milestone": "EMPTY", "batch": [], "reason": "No units defined."}

    if need_l3:
        # Candidates: A2 continuations OR READY (deps met) OR IN-PROG A1
        candidates = [
            u
            for u in need_l3
            if u["next_part"] == "A2" or u["status"] == "READY" or u["status"] == "IN-PROG"
        ]
        # Sort: A2 continuation > P0 > higher unlocks > all_cached > higher weight > ID
        candidates.sort(
            key=lambda u: (
                0 if u["next_part"] == "A2" else 1,
                PRIO_RANK.get(u["prio"], 9),
                -u["unlocks_count"],
                0 if u["all_cached"] else 1,
                -u["weight"],
                u["id"],
            )
        )
        batch: list[dict[str, Any]] = []
        planned_uncached: set[str] = set()
        for cand in candidates:
            if len(batch) >= max_batch:
                break
            new_stems = [s for s in cand["uncached_stems"] if s not in planned_uncached]
            # Cap uncached heavy binaries to <= 1-2 per batch (prefer <=1 if batch already has uncached)
            if len(planned_uncached) + len(new_stems) > 2 and batch:
                continue
            spec = f"{cand['id']}:{cand['next_part']}" if cand["next_part"] else cand["id"]
            batch.append(
                {
                    "spec": spec,
                    "id": cand["id"],
                    "part": cand["next_part"] or "A",
                    "prio": cand["prio"],
                    "weight": cand["weight"],
                    "unlocks": cand["unlocks_count"],
                    "all_cached": cand["all_cached"],
                    "uncached_stems": new_stems,
                    "target_gates": "L1,L2" if cand["next_part"] == "A1" else "L1,L2,L3",
                }
            )
            planned_uncached.update(new_stems)
        return {
            "milestone": "MILESTONE_1_L1_L3",
            "batch": batch,
            "extract_arg": ",".join(b["spec"] for b in batch),
            "reason": "Prioritized by A2 continuations, P0 bottlenecks, downstream unlocks, cache reuse, and <=2 new uncached binaries per batch.",
        }

    # Milestone 2: all units >= 70%, select Prompt B (L4-L5) bottom-up by layer
    need_100 = [u for u in unit_reports if u["pct"] < 100]
    if not need_100:
        return {"milestone": "COMPLETE", "batch": [], "reason": "All units reached 100% mastery (L1-L5)."}

    need_100.sort(key=lambda u: (u["layer"], PRIO_RANK.get(u["prio"], 9), u["id"]))
    batch = [
        {
            "spec": f"{u['id']}:B",
            "id": u["id"],
            "part": "B",
            "prio": u["prio"],
            "weight": u["weight"],
            "unlocks": 0,
            "all_cached": u["all_cached"],
            "uncached_stems": u["uncached_stems"],
            "target_gates": "L1,L2,L3,L4,L5",
        }
        for u in need_100[:max_batch]
    ]
    return {
        "milestone": "MILESTONE_2_PROMPT_B",
        "batch": batch,
        "extract_arg": ",".join(b["spec"] for b in batch),
        "reason": "All units >=70%; advancing bottom-up by layer for L4-L5 verification (Prompt B).",
    }


def extract_specs(report: dict[str, Any], spec_str: str) -> dict[str, Any]:
    raw_by_id = {u["id"]: u for u in report["_raw_units"]}
    rep_by_id = {u["id"]: u for u in report["units"]}
    split_cfg = report["_split_config"]
    constants = report["constants"]

    items: list[dict[str, Any]] = []
    for raw_item in spec_str.split(","):
        token = raw_item.strip()
        if not token:
            continue
        if ":" in token:
            uid, part = token.split(":", 1)
            uid = uid.strip().upper()
            part = part.strip().upper()
        else:
            uid = token.strip().upper()
            part = ""

        if uid not in raw_by_id:
            items.append({"spec": token, "error": f"Unknown unit ID '{uid}'"})
            continue

        raw = raw_by_id[uid]
        rep = rep_by_id[uid]
        split_entry = None
        if uid in split_cfg and part in ("A1", "A2"):
            split_entry = split_cfg[uid].get(part)

        if part == "B":
            effective_part = "B"
            gates_hint = "L1,L2,L3,L4,L5"
        elif split_entry:
            effective_part = part
            gates_hint = split_entry.get("gatesHint") or ("L1,L2" if part == "A1" else "L1,L2,L3")
        else:
            effective_part = "A"
            gates_hint = "L1,L2,L3"

        dep_files = [
            f"{d}_{raw_by_id[d].get('slug', '')}.md" if d in raw_by_id else f"{d}_*.md"
            for d in (raw.get("deps") or [])
        ]

        items.append(
            {
                "spec": f"{uid}:{effective_part}",
                "id": uid,
                "part": effective_part,
                "slug": raw.get("slug", ""),
                "layer": raw.get("layer", 0),
                "weight": raw.get("weight", 0),
                "prio": raw.get("prio", "P2"),
                "title": raw.get("title", ""),
                "titleTag": split_entry.get("titleTag") if split_entry else None,
                "binFiles": list(raw.get("binFiles") or []),
                "extraPaths": list(raw.get("extraPaths") or []),
                "cache_status": rep["cache_status"],
                "uncached_stems": rep["uncached_stems"],
                "docs": list(split_entry.get("docs")) if split_entry else list(raw.get("docs") or []),
                "deps": dep_files,
                "anchors": list(split_entry.get("anchors")) if split_entry else list(raw.get("anchors") or []),
                "focus": split_entry.get("focus") if split_entry else raw.get("focus", ""),
                "edgeFocus": raw.get("edgeFocus", ""),
                "gatesHint": gates_hint,
                "gateSummary": split_entry.get("gateSummary") if split_entry else gates_hint,
                "current_gates": rep["gates"],
                "current_pct": rep["pct"],
                "md_path": rep["md_path"],
                "md_exists": rep["md_exists"],
                "ev_path": rep["ev_path"],
                "ev_exists": rep["ev_exists"],
                "existing_note": rep["note"],
            }
        )

    return {
        "tracker_path": report["tracker_path"],
        "constants": constants,
        "cached_stems": sorted(report["caches"].keys()),
        "items": items,
    }


def render_text(report: dict[str, Any]) -> str:
    s = report["summary"]
    dag = report["dag"]
    lines: list[str] = []
    lines.append(f"Tracker: {report['tracker_path']}")
    lines.append(f"Parser: {report['parser']} | UpdatedAt: {report['updatedAt'] or '—'}")
    lines.append(
        f"Global Mastery: {s['global_mastery_pct']:.2f}% / 100.00% | Milestone: {s['milestone']}"
    )
    lines.append(
        f"Units Started: {s['started']}/{s['total_units']} | "
        f"L1-L3 (70%): {s['l3_reached']}/{s['total_units']} | "
        f"Complete (100%): {s['done_100']}/{s['total_units']}"
    )
    lines.append(
        f"DAG Check: {'OK' if dag['valid'] else 'INVALID'} "
        f"(units={dag['unit_count']}, total_weight={dag['total_weight']}, "
        f"missing_deps={len(dag['missing_deps'])}, cycles={len(dag['cycles'])})"
    )
    if not dag["valid"]:
        if not dag["weight_ok"]:
            lines.append(f"  [!] Total weight is {dag['total_weight']} (expected 100)")
        if dag["missing_deps"]:
            lines.append(f"  [!] Missing deps: {', '.join(dag['missing_deps'])}")
        if dag["cycles"]:
            lines.append(f"  [!] Cycles: {', '.join(dag['cycles'])}")

    lines.append("")
    for lr in report["layers"]:
        lpct = (lr["earned"] / lr["weight"] * 100.0) if lr["weight"] else 0.0
        lines.append(f"=== {lr['name']} — {lr['earned']:.2f}/{lr['weight']} pts ({lpct:.1f}%) ===")
        for u in lr["units"]:
            gstr = ",".join(u["gates"]) if u["gates"] else "-"
            cache_tag = "CACHED" if u["all_cached"] else f"NEW:{','.join(u['uncached_stems'])}"
            part_tag = f" [next:{u['next_part']}]" if u["next_part"] else ""
            lines.append(
                f"  {u['id']} [{u['prio']}] w={u['weight']:2d} | {u['pct']:3d}% [{gstr:14s}] | "
                f"md={int(u['md_exists'])} ev={int(u['ev_exists'])} | {u['status']:14s} | "
                f"unlocks={u['unlocks_count']:2d} | {cache_tag}{part_tag} | {u['title']}"
            )

    lines.append("")
    lines.append(f"Ghidra Caches ({len(report['caches'])}): {', '.join(sorted(report['caches'])) or 'none'}")
    if report["tmp_ghidra_dirs"]:
        lines.append(f"Leftover /tmp ghidra dirs ({len(report['tmp_ghidra_dirs'])}): {', '.join(report['tmp_ghidra_dirs'])}")
    else:
        lines.append("Leftover /tmp ghidra dirs: none")

    if report["drift"]:
        lines.append("")
        lines.append("DRIFT DETECTED (checked in .md but missing in EMBEDDED_PROGRESS):")
        for d in report["drift"]:
            lines.append(
                f"  - {d['unit']}: missing {','.join(d['missing_in_tracker'])} "
                f"(md={','.join(d['md_gates'])}, tracker={','.join(d['tracker_gates'])})"
            )
    else:
        lines.append("Drift Check: OK (zero drift between .md checklists and EMBEDDED_PROGRESS)")

    if report["anomalies"]:
        lines.append("")
        lines.append("ANOMALIES:")
        for a in report["anomalies"]:
            lines.append(f"  - {a}")

    rec = report["recommendation"]
    lines.append("")
    lines.append(f"RECOMMENDED NEXT BATCH ({rec['milestone']}):")
    if rec["batch"]:
        lines.append(f"  extract_arg: {rec['extract_arg']}")
        for b in rec["batch"]:
            cache_note = "all-cached (-noanalysis)" if b["all_cached"] else f"init cache: {','.join(b['uncached_stems'])}"
            lines.append(
                f"  - {b['spec']} [{b['prio']}] w={b['weight']} unlocks={b['unlocks']} "
                f"gates={b['target_gates']} ({cache_note})"
            )
    else:
        lines.append(f"  {rec['reason']}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Inspect *_RE_Learning_Tracker.html, study notes, Ghidra cache, and next batch."
    )
    parser.add_argument("--workspace", default=".", help="Workspace root directory.")
    parser.add_argument("--tracker", default=None, help="Explicit path to tracker HTML file.")
    parser.add_argument(
        "--extract",
        default=None,
        help="Comma-separated unit specs to export as JSON (e.g. U13:A2,U16,U03 or U01:B).",
    )
    parser.add_argument("--json", action="store_true", help="Print full status report as JSON.")
    args = parser.parse_args()

    workspace = Path(args.workspace).expanduser().resolve()
    try:
        tracker_path = discover_tracker(workspace, args.tracker)
    except (FileNotFoundError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    report = inspect_workspace(workspace, tracker_path)

    if args.extract:
        payload = extract_specs(report, args.extract)
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    if args.json:
        out = {k: v for k, v in report.items() if not k.startswith("_")}
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0

    print(render_text(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
