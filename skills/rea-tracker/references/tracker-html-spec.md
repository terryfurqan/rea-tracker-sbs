# Tracker HTML Specification (`<AppSlug>_RE_Learning_Tracker.html`)

Blueprint for the self-contained interactive dashboard generated during Phase 1 of `rea-tracker`. The file acts as both the **human progress UI** and the **machine-updated state store** (`EMBEDDED_PROGRESS`).

## 1. File Naming & Location
- Path: `<WorkspaceRoot>/<AppSlug>_RE_Learning_Tracker.html` (must match `*_RE_Learning_Tracker.html` so `update_tracker.py` and `inspect_tracker.py` auto-discover it).
- Companion files under `<WorkspaceRoot>/re-study-notes/`:
  - `README.md` (index + Evidence Ledger template)
  - `update_tracker.py` (copied from `rea-tracker/scripts/update_tracker.py`)
  - `evidence/` (per-unit `Uxx_evidence.json` bundles)
  - `.ghidra-cache/` (created lazily on first Ghidra run)

## 2. Required Top-Level JS Constants
Place these `const` declarations at the top of `<script>` before any DOM helper functions:

```js
const APP_INITIALS = "<short target initials, e.g. MVM-18>";
const WORKSPACE_ROOT = "<abs path>";
const BASE_PATH = "<abs path to target app/binaries>";
const NOTES_DIR = "<WORKSPACE_ROOT>/re-study-notes";
const EVIDENCE_DIR = "<NOTES_DIR>/evidence";
const README_TEMPLATE = "<NOTES_DIR>/README.md";
const TRACKER_HTML = "<WORKSPACE_ROOT>/<AppSlug>_RE_Learning_Tracker.html";
const TRACKER_UPDATER = "<NOTES_DIR>/update_tracker.py";
const SKILL_PATH = "$HOME/.gemini/config/skills/REA/SKILL.md";
const SKILL_NATIVE_REF = "$HOME/.gemini/config/skills/REA/references/native-and-artifacts.md";
const REA_CLI = "<resolved path or null>";
const HOPPER_BIN = "<resolved path or null>";
const GHIDRA_DIR = "<resolved path or null>";
const JDK21_HOME = "<resolved path or null>";
const GHIDRA_CACHE_DIR = "<NOTES_DIR>/.ghidra-cache";
const STORAGE_KEY = "<app_slug>_re_tracker_v1";
```

## 3. Required Data Schemas

### `LAYERS`
Array of architectural layers ordered bottom-up (foundation → shell → data model → rendering/UI → tooling → core domain → advanced modules → I/O & synthesis). Layer `weight` values must sum to `100`.
```js
const LAYERS = [
  { id: 1, name: "L1 · <Layer Name>", weight: 12, desc: "...", bins: "foo.dll, bar.dll" }
];
```

### `GATE_META`
Standard 5-gate mastery rubric summing to `100` per unit:
```js
const GATE_META = [
  { id: "L1", pct: 20, label: "L1 — Inventaris & Peta Simbol" },
  { id: "L2", pct: 20, label: "L2 — Entry Points & Control Flow" },
  { id: "L3", pct: 30, label: "L3 — Dekompilasi Logika Inti & Matematika" },
  { id: "L4", pct: 20, label: "L4 — Aliran Data Lintas-Modul & Invarian" },
  { id: "L5", pct: 10, label: "L5 — Siap Audit Bug / Verified 100%" }
];
```

### `UNITS`
Each unit is an atomic curriculum item with a **Unit Sub-Prompt** (Prompt A, optional A1/A2, and Prompt B). Sum of `weight` across all units must equal `100`. `deps` must form a DAG (no missing IDs, no cycles).
```js
const UNITS = [
  {
    id: "U01",
    slug: "core_utilities",
    layer: 1,
    weight: 4,
    prio: "P0", // P0 (critical/bottleneck), P1 (high/module), P2 (supporting/IO)
    deps: [],
    title: "Human-readable title",
    bins: ["bin/core.dll (720 KB · 1,596 exports)"],
    binFiles: ["bin/core.dll"],
    docs: ["doc/help/intro.htm"],
    anchors: ["ns::ClassA", "ns::FunctionB"],
    focus: "Core analysis scope for L1–L3.",
    edgeFocus: "Edge cases to check in L4–L5 (division by zero, precision, sign conventions, concurrency)."
  }
];
```
Optional field: `extraPaths: ["data/"]` for non-binary runtime asset units.

### `SPLIT_A_CONFIG` (Optional)
Use for oversized units (>15–20 heavy seed classes or multi-algorithm engines) so a single session stays sharp and within context budget:
```js
const SPLIT_A_CONFIG = {
  U07: {
    A1: {
      label: "Prompt A1 — <Part 1>",
      titleTag: "Sesi A1 (<Part 1>)",
      anchors: ["..."],
      docs: ["..."],
      focus: "...",
      gatesHint: "L1,L2",
      gateSummary: "L1–L2 (mark L3 only after A1+A2 merge)"
    },
    A2: {
      label: "Prompt A2 — <Part 2>",
      titleTag: "Sesi A2 (<Part 2>)",
      anchors: ["..."],
      docs: ["..."],
      focus: "Merge with A1 ledger first; complete remaining L3.",
      gatesHint: "L1,L2,L3",
      gateSummary: "L1, L2, and L3 complete (A1+A2 merged)"
    }
  }
};
```

## 4. Exact Auto-Sync Marker Block
`update_tracker.py` and `inspect_tracker.py` rely on these exact markers and variable name:
```js
// === AUTO_PROGRESS_START ===
const EMBEDDED_PROGRESS = {
  "updatedAt": null,
  "checks": {},
  "notes": {}
};
// === AUTO_PROGRESS_END ===
```

### Browser `localStorage` Sync Rule
On page load:
- Compare `EMBEDDED_PROGRESS.updatedAt` with `saved.embeddedSyncedAt` from `localStorage`.
- When `EMBEDDED_PROGRESS.updatedAt` is newer (or `saved` is empty), refresh `state.checks` and `state.notes` from `EMBEDDED_PROGRESS` and store the new `embeddedSyncedAt`.
- When `updatedAt` matches, keep any local UI state (`open`, `promptTab`, provider) while ensuring gates marked `true` in `EMBEDDED_PROGRESS` stay `true` and empty notes are backfilled.
- Result: the user simply refreshes the browser after any Gemini Task completes — zero manual checkbox clicking.

## 5. Required Interactive UI Tabs
1. **Tracker & Sub-Prompts**: search bar, layer/status/priority filters, expand/collapse all, default provider selector (`ghidra`/`hopper`), unit cards showing gate pills, progress bar, note preview, and one-click copy buttons for each Unit Sub-Prompt (`Prompt A` or `A1`/`A2`, plus `Prompt B`). Generated prompt prose must always use `APP_INITIALS` and never name the full program/vendor.
2. **Architecture & Dependency Map**: per-layer progress cards, binary dependency flow diagram (verified from PE/Mach-O/ELF imports), and explicit **IN SCOPE** vs **OUT OF SCOPE** boxes.
3. **Roadmap 3 Milestones & Toolchain**:
   - Milestone 1: all units L1–L3 (70%) via bottom-up topological loops.
   - Milestone 2: all units L4–L5 (100%) via Prompt B cross-module audits.
   - Milestone 3: end-to-end synthesis & bug-hunt readiness.
   - Detected local tool paths & Ghidra cache usage notes.
4. **Bug-Hunt Prompt Generator**: pick any unit + bug symptom description → emits a focused static audit prompt grounded in that unit's `Uxx_<slug>.md` and `evidence/Uxx_evidence.json`. Generated prompt prose must always use `APP_INITIALS` and never name the full program/vendor.

## 6. Visual Design Baseline
- Single-file HTML + inline CSS + inline vanilla JS (no external CDN dependencies so it works offline via `file://`).
- Dark high-contrast palette (`#070b12` background, `#111a2a` cards, `#1e2d45` borders, cyan/emerald/amber/violet accents, system sans + monospace stack).
- Top hero card with circular SVG progress ring, linear progress bar, stat pills (Global Mastery, Units Started, L1–L3 Done, 100% Done, Last Sync), and quick utility actions (Export JSON, Reset Local Override).
- Responsive layout down to tablet widths.
