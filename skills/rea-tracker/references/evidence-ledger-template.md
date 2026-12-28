# Evidence Ledger Template (`re-study-notes/`)

Standard format for `re-study-notes/README.md`, per-unit Markdown ledgers (`Uxx_<slug>.md`), and machine-readable evidence bundles (`evidence/Uxx_evidence.json`).

## 1. `re-study-notes/README.md` Structure
Include:
1. Target application title, total in-scope binaries, and total exported symbol count (if measured).
2. Explicit **Out of Scope** box (licensing/DRM/activation components and generic third-party runtimes treated strictly as external API boundaries).
3. File naming convention: `<UNIT_ID>_<slug>.md` and `evidence/<UNIT_ID>_evidence.json`.
4. Full index table of all Study Units (`ID`, `Layer`, `Weight`, `Title`, `Note File`).
5. Copy-pasteable 7-section Evidence Ledger template (below).

## 2. Mandatory 7-Section Template (`Uxx_<slug>.md`)

```markdown
# <UNIT_ID> — <Unit Title>

- **Layer / Bobot**: <Layer> | <Weight> poin
- **Status Mastery**: [ ] L1 (20%) | [ ] L2 (40%) | [ ] L3 (70%) | [ ] L4 (90%) | [ ] L5 (100%)
- **Tanggal & Provider RE**: <YYYY-MM-DD> | <ghidra / hopper / ida>

## 1. Metadata Binary & Ground Truth
| File | Ukuran | Arsitektur | SHA-256 | Catatan Dependensi |
| --- | --- | --- | --- | --- |
| `<relative/path>` | ... | PE64 x86_64 / Mach-O / ELF | ... | ... |

- **Referensi Manual / Schema**: `<path ke manual/docs/schema>`

## 2. Peta Kelas, Namespace & Fungsi Kunci (L1–L2)
| Simbol / Alamat | Peran | Pemanggil / Entry Point (xrefs) |
| --- | --- | --- |
| ... | ... | ... |

## 3. Ringkasan Dekompilasi & Logika Inti / Matematika (L3)
- **Pseudocode / Alur Eksekusi**: ...
- **Formula / Algoritma Numerik & Kesesuaian dengan Teori**: ...
- **Mutasi State & Efek Samping**: ...

## 4. Aliran Data Lintas-Modul & Invarian (L4)
- **Struktur Data & Kepemilikan**: ...
- **Transformasi Koordinat / Unit / Konvensi Tanda**: ...
- **Undo/Redo, Error Handling & Konkurensi**: ...

## 5. Evidence Ledger (Pisahkan Fakta vs Dugaan)
### Observasi (Fakta langsung dari binary/doc + Evidence ID & alamat)
- `[EV-<UNIT_ID>-01]` ...

### Inferensi (Kesimpulan analitis dari observasi)
- ...

### Unknowns / Batasan Cakupan
- ...

## 6. Potential Bug Surfaces / Failure Modes (L5 — Siap Audit Bug)
- [ ] **Numerical / Precision / Tolerance**: ...
- [ ] **Degenerate Geometry / Boundary Case**: ...
- [ ] **Unit / CRS / Sign Convention Mismatch**: ...
- [ ] **State Mutation / Null Pointer / Memory / Threading**: ...

## 7. Checklist Verifikasi 100%
- [ ] L1 — Inventaris simbol, header binary, dependensi & manual anchor lengkap
- [ ] L2 — Entry points & control flow UI → Controller → Engine terlacak via xrefs
- [ ] L3 — Metode inti didekompilasi & dicocokkan dengan teori/dokumen
- [ ] L4 — Aliran data lintas-modul, koordinat/unit, undo/redo & konkurensi terverifikasi
- [ ] L5 — Evidence ledger & potential bug surfaces terdokumentasi tanpa gap kritis
```

> **Checklist parsing rule**: `inspect_tracker.py` reads top-level checkboxes matching `^- [x] L[1-5]` to detect drift against `EMBEDDED_PROGRESS`. Keep the exact `- [x] L1` .. `- [x] L5` format in Section 7.

## 3. `evidence/Uxx_evidence.json` Schema Conventions
Keep bundles compact, structured, and easy to merge across `A1` → `A2` → `B`:

```json
{
  "unit_id": "U01",
  "title": "...",
  "layer": 1,
  "weight": 4,
  "generated_at": "2026-12-26T00:00:00+07:00",
  "provider": "ghidra 12.1.4 analyzeHeadless",
  "gates_verified": ["L1", "L2", "L3"],
  "scope_exclusions": ["FlexNet Publisher / DRM"],
  "binaries": [
    { "path": "bin/...", "size_bytes": 0, "arch": "PE64 x86_64", "sha256": "..." }
  ],
  "evidence": [
    {
      "id": "EV-U01-01",
      "kind": "observation",
      "symbol": "ns::Class::method",
      "address": "0x180001000",
      "summary": "Concrete verified fact from binary or documentation."
    }
  ],
  "functions": [],
  "bug_surfaces": [],
  "unknowns": []
}
```

### Merge-First Rules
- Before writing `Uxx_<slug>.md` or `evidence/Uxx_evidence.json`, check whether the file already exists.
- If it exists (mandatory for `A2` continuations and `Prompt B` audits), read the full existing content, preserve all previously verified `[EV-Uxx-NN]` entries, addresses, and observations, continue numbering from the highest existing Evidence ID, and append/reconcile new findings. Never blind-overwrite.
