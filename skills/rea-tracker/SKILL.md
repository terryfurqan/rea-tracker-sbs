---
name: rea-tracker
description: >-
  Build and conduct long-horizon Reverse Engineering learning trackers with
  Single-Agent Sequential Loop execution prompts for Gemini Task offloading.
  Use when invoking /rea-tracker, creating an RE learning tracker HTML for a
  target app/binary, or saying "update", "progress", or "next step" inside an
  active *_RE_Learning_Tracker.html workspace to sync progress and generate the
  next execution prompt until 100% mastery.
---

# REA Tracker

Run a two-role loop that drives reverse engineering of a multi-binary app from 0% to 100% mastery:

- **Conductor (this session)**: builds and verifies the tracker, reconciles progress, checks drift, and emits the next Execution Prompt immediately.
- **Offloaded Worker (fresh Gemini Task)**: executes the emitted **Single-Agent Sequential Loop** prompt (2–3 units, strict per-unit checkpointing, no subagents), writes ledgers, updates `EMBEDDED_PROGRESS` via `update_tracker.py`, and clears `/tmp/ghidra_work_*`.

Two prompt tiers exist by design:
- **Unit Sub-Prompts** live inside `<AppSlug>_RE_Learning_Tracker.html` (`Prompt A`, optional `A1`/`A2`, `Prompt B`) — atomic curriculum specs per unit.
- **Execution Prompts** are emitted in chat — dependency-cleared, cache-aware **Single-Agent Sequential Loop** batches tailored for Gemini Task offloading.

Helper scripts live beside this file:
- `scripts/inspect_tracker.py` — read-only state inspector, DAG validator, drift detector, cache checker, batch recommender, and `--extract` metadata exporter.
- `scripts/update_tracker.py` — atomic, `flock`-protected `EMBEDDED_PROGRESS` updater (copied into each workspace's `re-study-notes/`).

## Step 0 — Detect Mode

Look for `*_RE_Learning_Tracker.html` in the active workspace root:
- **Missing** → run **Phase 1 — Bootstrap**.
- **Present** → run **Phase 2 — Update & Next-Step Loop**.

## Phase 1 — Bootstrap (New Target)

1. **Recon & lock scope**: inspect target binaries, docs/manuals, schemas, and runtime assets. Set a short `APP_INITIALS` code recognizable to the user (e.g. `MVM-18`) to use in all emitted prompts instead of the full program/vendor name so workers cannot bypass objective analysis via pre-trained memory. Record explicit **IN SCOPE** vs **OUT OF SCOPE** (exclude licensing/DRM/activation components; treat generic third-party runtimes as external API boundaries). Detect installed tools (`rea`, `ghidra` + JDK, `hopper`/`ida`).
2. **Decompose into a DAG**: organize Study Units `U01`..`Uxx` across ordered layers (foundation → shell → data model → rendering → tooling → domain core → specialized modules → I/O & synthesis). Ensure total `weight == 100` and acyclic `deps`. Split oversized units into `A1`/`A2` in `SPLIT_A_CONFIG`.
3. **Create tracker & ledger scaffold**: read [tracker-html-spec.md](references/tracker-html-spec.md) and [evidence-ledger-template.md](references/evidence-ledger-template.md), then write:
   - `<WorkspaceRoot>/<AppSlug>_RE_Learning_Tracker.html`
   - `<WorkspaceRoot>/re-study-notes/README.md`
   - `<WorkspaceRoot>/re-study-notes/update_tracker.py` (copied from `scripts/update_tracker.py`)
   - `<WorkspaceRoot>/re-study-notes/evidence/`
4. **Validate**: run `python3 $HOME/.gemini/config/skills/rea-tracker/scripts/inspect_tracker.py --workspace "<WorkspaceRoot>"`. Fix any `INVALID` DAG, weight sum ≠ 100, or parser issue before continuing.
5. **Emit Execution Prompt #1**: extract the recommended starter batch with `--extract <extract_arg>`, read [execution-prompt-template.md](references/execution-prompt-template.md), and output in **one response**:
   - Concise scope, layer map, and tracker link (`file://`).
   - **Execution Prompt #1** (2–3 foundation `READY` units, Single-Agent Sequential Loop) wrapped in a 4-backtick block. Always refer to the target strictly by `<APP_INITIALS>` in prompt prose (never include the full program/vendor name) and include the explicit *evidence-only / anti-recall* rule.

**Done when**: tracker HTML, ledger README, and `update_tracker.py` pass `inspect_tracker.py` (`DAG Check: OK`) AND Execution Prompt #1 is printed in chat.

## Phase 2 — Update & Next-Step Loop

Run whenever the user reports back (`"update"`, `"update!!"`, `"lanjut"`, `"progress"`, `"next prompt"`):

1. **Inspect**: run `python3 $HOME/.gemini/config/skills/rea-tracker/scripts/inspect_tracker.py --workspace "<WorkspaceRoot>"`.
2. **Sync drift**: if `DRIFT DETECTED` shows gates checked in `re-study-notes/U*.md` missing from `EMBEDDED_PROGRESS`, run `<WorkspaceRoot>/re-study-notes/update_tracker.py --unit <ID> --gates <MISSING> --append-note "Synced from ledger checklist"`. Flag any leftover `/tmp/ghidra_*` dirs or anomalously small `evidence/*.json` files.
3. **Check 100% completion**: if `Milestone: COMPLETE` (`100.00%`, all units `L1–L5`), present the final synthesis & bug-surface overview and stop (no further execution prompt).
4. **Extract next batch**: take `extract_arg` from `inspect_tracker.py` (or adjust if the user named specific units). Prioritize:
   - **Milestone 1** (any unit <70%): `A2` continuations → `P0` bottlenecks with highest downstream unlocks → all-cached `-noanalysis` units → `P1`/`P2` layer-closers (keep new uncached heavy binaries ≤2 per batch).
   - **Milestone 2** (all units ≥70%): `Prompt B` (`L4–L5` → 100%) bottom-up by layer, 2–3 units per batch.
   Run `inspect_tracker.py --workspace "<WorkspaceRoot>" --extract "<BATCH_SPEC>"` to pull exact paths, anchors, docs, cache status, and existing note presence.
5. **Emit progress + next Execution Prompt**: read [execution-prompt-template.md](references/execution-prompt-template.md) if not loaded this session, and reply in **one turn** with:
   - Progress delta, compact layer table, newly completed unit highlights (clickable `file://` links), and Ghidra cache summary.
   - The next **Single-Agent Sequential Loop Execution Prompt** in a 4-backtick block — emit it immediately without asking whether the user wants it. Use `<APP_INITIALS>` only (no full program/vendor name in prompt prose) and include the explicit objectivity / evidence-only (*anti-recall*) instruction.

**Done when**: drift is reconciled (or verified zero), progress is reported with real file links, AND the next ready-to-paste Execution Prompt is emitted (unless Mastery == 100%).
