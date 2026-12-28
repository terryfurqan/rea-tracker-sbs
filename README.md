# REA Tracker & Manual SBS (Fork of REA)

> **Fork & Extension Notice:** This repository is a **fork and workflow extension of [REA — Reverse Engineer Anything (`morluto/rea`)](https://github.com/morluto/rea)**.  
> The core `REA` agent skill included under [`skills/REA/`](skills/REA/) originates from `morluto/rea` (MIT License, © 2026 `morluto`).  
> Built on top of REA, this fork adds two long-horizon companion skills: **`rea-tracker`** and **`rea-manual-sbs`**.

---

## Included Skills

| Skill | Folder | Description |
| :--- | :--- | :--- |
| **`REA`** | [`skills/REA/`](skills/REA/) | Upstream Reverse Engineer Anything skill (v37, 170 tools) for native, managed, Electron/JS, packaged, firmware, and browser reverse engineering. *(Machine-specific local host notes excluded.)* |
| **`rea-tracker`** | [`skills/rea-tracker/`](skills/rea-tracker/) | Two-role learning tracker & DAG orchestrator driving multi-binary reverse engineering from **0% to 100% mastery**, with atomic `flock`-protected tracker updates (`update_tracker.py`), drift detection (`inspect_tracker.py`), and Single-Agent Sequential Loop execution prompts. |
| **`rea-manual-sbs`** | [`skills/rea-manual-sbs/`](skills/rea-manual-sbs/) | **Manual Step-by-Step (Human-in-the-Loop)** companion for `rea-tracker`. Generates zero-friction 1× copy-paste Ghidra Headless dump commands (`DumpForLLM.java`) wrapped in `bash <<'EOF' ... EOF`, analyzes resulting `.md` dumps, builds 7-section Evidence Ledgers, and syncs progress back to `*_RE_Learning_Tracker.html`. |

---

## Repository Structure

```text
rea-tracker-sbs/
├── README.md
├── LICENSE
├── install.sh
└── skills/
    ├── REA/
    │   ├── SKILL.md
    │   └── references/
    ├── rea-tracker/
    │   ├── SKILL.md
    │   ├── references/
    │   │   ├── evidence-ledger-template.md
    │   │   ├── execution-prompt-template.md
    │   │   └── tracker-html-spec.md
    │   └── scripts/
    │       ├── inspect_tracker.py
    │       └── update_tracker.py
    └── rea-manual-sbs/
        ├── SKILL.md
        ├── references/
        │   └── cli-template.md
        └── scripts/
            └── DumpForLLM.java
```

---

## Quick Install

Install all three skills into `~/.gemini/config/skills/`:

```bash
git clone https://github.com/terryfurqan/rea-tracker-sbs.git
cd rea-tracker-sbs
./install.sh
```

Or copy only the skills you need manually into your agent's skills directory:

```bash
cp -R skills/REA skills/rea-tracker skills/rea-manual-sbs ~/.gemini/config/skills/
```

---

## How the Workflow Fits Together

1. **Bootstrap a multi-binary target (`/rea-tracker`)**
   - Creates `<AppSlug>_RE_Learning_Tracker.html`, `re-study-notes/README.md`, `re-study-notes/update_tracker.py`, and `re-study-notes/evidence/`.
   - Validates the unit DAG (`weight == 100`, acyclic dependencies) with `inspect_tracker.py`.
2. **Choose your execution mode**
   - **Autonomous offloading (`/rea-tracker`)**: emits dependency-cleared **Single-Agent Sequential Loop** prompts for fresh worker sessions that use `REA` directly.
   - **Human-in-the-Loop manual execution (`/rea-manual-sbs`)**: emits a single 1× copy-paste `bash <<'EOF' ... EOF` Ghidra Headless command (`DumpForLLM.java`) so you run the dump locally, then feed the `.md` output back for Evidence Ledger synthesis and tracker syncing.
3. **Track to 100% mastery**
   - Both workflows share the exact same `*_RE_Learning_Tracker.html`, 7-section Evidence Ledger format, `evidence/*.json`, and persistent `.ghidra-cache/` layout.

---

## Prerequisites

- **Python 3** (for `inspect_tracker.py` and `update_tracker.py`)
- **Ghidra + JDK 21** (required for `rea-manual-sbs` headless dumps via `DumpForLLM.java` and native analysis)
- **REA MCP server / CLI** (`rea-agents`, see upstream [`morluto/rea`](https://github.com/morluto/rea)) for automated analysis workflows

---

## Attribution & License

- Upstream project: **[morluto/rea](https://github.com/morluto/rea)** — Reverse Engineer Anything (MIT License, Copyright © 2026 `morluto`).
- Companion skills (`rea-tracker` and `rea-manual-sbs`): Forked/extended by [`terryfurqan`](https://github.com/terryfurqan) under the same [MIT License](LICENSE).
