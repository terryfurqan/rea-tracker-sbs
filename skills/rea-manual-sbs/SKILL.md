---
name: rea-manual-sbs
description: >-
  Reverse Engineering Analysis — Manual Step-by-Step (Human-in-the-Loop)
  companion for rea-tracker. Use when invoking /rea-manual-sbs, generating a
  single 1x copy-paste Ghidra Headless dump script (.md) for manual terminal
  execution, or analyzing dump outputs to write Evidence Ledgers and sync
  progress back to *_RE_Learning_Tracker.html.
---

# REA Manual Step-by-Step (`rea-manual-sbs`)

Pendamping resmi **`rea-tracker`** untuk mode kerja **Human-in-the-Loop Manual Execution**:

- **Peran Agen (LLM)**: **TIDAK** menjalankan Ghidra atau disassembler sendiri. Agen hanya:
  1. Membaca status progres, DAG, drift, dan metadata unit dari `*_RE_Learning_Tracker.html` via `inspect_tracker.py`.
  2. Menghasilkan **1 blok perintah CLI siap 1× copy-paste** agar pengguna menjalankannya secara manual di terminal untuk mengekstrak dump statis (`.md`).
  3. Membaca file hasil dump `.md` (atau teks yang ditempel pengguna) untuk menyusun analisis arsitektur, menulis/menggabungkan Evidence Ledger 7 bagian, dan menyinkronkan progres ke tracker via `update_tracker.py`.
- **Kompatibilitas Penuh dengan `rea-tracker`**:
  - Inspector (read-only): `$HOME/.gemini/config/skills/rea-tracker/scripts/inspect_tracker.py`
  - Template ledger 7 bagian: `$HOME/.gemini/config/skills/rea-tracker/references/evidence-ledger-template.md`
  - Output catatan studi: `<WorkspaceRoot>/re-study-notes/<UNIT>_<slug>.md` dan `<WorkspaceRoot>/re-study-notes/evidence/<UNIT>_evidence.json`
  - Auto-updater tracker: `<WorkspaceRoot>/re-study-notes/update_tracker.py`
  - Cache Ghidra persisten (default): `<GHIDRA_CACHE_DIR>/<stem>/` (`re-study-notes/.ghidra-cache/<stem>/`); tetap kompatibel membaca proyek legacy di `<WorkspaceRoot>/manual-dump/ghidra_proj/`.
- **Asset lokal skill ini**:
  - `scripts/DumpForLLM.java` — skrip Ghidra Headless generik (menerima `<output_md_path> <max_funcs> <anchor1> ...`, mendukung Defined Strings, Symbol Table Export/Import/API + thunk/IAT slot, dan `addr:0x...`).
  - `references/cli-template.md` — template heredoc `bash <<'EOF' ... EOF` yang zero-friction di `zsh` interaktif macOS (1× copy-paste), mode lanjutan `addr:0x...`, mode standalone, dan prompt pendamping anti-recall.

---

## Step 0 — Deteksi Workspace & Mode

1. Jalankan inspector (read-only):
   ```bash
   python3 $HOME/.gemini/config/skills/rea-tracker/scripts/inspect_tracker.py --workspace "<WorkspaceRoot>"
   ```
2. Jika `*_RE_Learning_Tracker.html` **tidak ditemukan**, hentikan proses dan arahkan pengguna untuk membuat tracker terlebih dahulu menggunakan `/rea-tracker`.
3. Deteksi niat pengguna:
   - **Mode A (Generate Script)** — default, atau kata kunci `"next"`, `"lanjut"`, `"siapkan Uxx"`, `"dump fungsi 0x..."` → jalankan **Fase 1**.
   - **Mode B (Analyze Output & Sync)** — pengguna mengirim file/path hasil dump `.md`, menempel hasil dump di chat, atau berkata `"analisis"`, `"baca hasil"`, `"sync"` → jalankan **Fase 2**.

---

## Fase 1 — Generate 1× Copy-Paste CLI Script (Tanpa Eksekusi Ghidra oleh Agen)

1. Ekstrak metadata unit target (default **1–2 unit** agar fokus dan ramah konteks LLM):
   ```bash
   python3 $HOME/.gemini/config/skills/rea-tracker/scripts/inspect_tracker.py --workspace "<WorkspaceRoot>" --extract "<UNIT_SPEC>"
   ```
   - Jika pengguna meminta dump lanjutan fungsi spesifik (`0x...`), tetap gunakan konstanta path (`JDK21_HOME`, `GHIDRA_DIR`, `GHIDRA_CACHE_DIR`, `BASE_PATH`) dari hasil `--extract`.
   - Periksa juga apakah `<WorkspaceRoot>/manual-dump/ghidra_proj/` sudah menyimpan file `.gpr` yang cocok bila `GHIDRA_CACHE_DIR` masih kosong (agar pengguna tidak perlu import ulang).
2. Baca [cli-template.md](references/cli-template.md) lalu susun **1 blok shell tunggal siap 1× copy-paste**:
   - **Wajib `bash <<'EOF' ... EOF`**: baris pertama blok **wajib** `bash <<'EOF'` dan baris terakhir **wajib** `EOF`, dengan `set -euo pipefail` di awal isi heredoc. **Dilarang keras** menaruh komentar `#` atau teks apa pun di luar heredoc `<<'EOF'` karena `zsh` interaktif macOS menonaktifkan `INTERACTIVE_COMMENTS` secara default.
   - **UX "Manjakan User"**: seluruh variabel dan path wajib sudah terisi konkret sehingga skrip 100% siap **1× copy-paste → Enter → langsung jalan** tanpa user perlu mengedit variabel, menghapus komentar, atau mengatur `~/.zshrc`. Gabungkan seluruh dump dalam satu batch menjadi **satu blok tunggal**, dan selalu akhiri dengan ringkasan ukuran file (`ls -lh`, `wc -l`) serta perintah `pbcopy` siap pakai.
   - Output default: `<WorkspaceRoot>/manual-dump/<UNIT>_<slug>.md` (atau `<UNIT>_<slug>_<bin_stem>.md` bila unit punya >1 binary).
   - Gunakan `max_funcs` yang proporsional (default `15`–`25`).
   - Beri prefix `str:` pada anchor yang diawali karakter `-` (contoh: `str:--help`) agar tidak terbaca sebagai opsi oleh `analyzeHeadless`.
   - Untuk dump lanjutan alamat tertentu, gunakan prefix `addr:0x...` dan template bagian 3 di `cli-template.md`.
   - Gunakan `scripts/DumpForLLM.java` dari direktori skill secara default (pakai mode *standalone* hanya jika pengguna memintanya).
3. Sertakan juga **Prompt Pendamping Ringkas** (opsional, dari bagian 5 `cli-template.md`) yang **hanya menyebut `APP_INITIALS`** (*anti-recall*) beserta contoh perintah `pbcopy` untuk menyalin file `.md` ke LLM eksternal.
4. **ATURAN KERAS FASE 1**: **DILARANG** menjalankan `analyzeHeadless`, Ghidra, Hopper, IDA, atau disassembler lain sendiri. Berhenti setelah menampilkan skrip, lalu minta pengguna menjalankannya secara manual di terminal dan kembali membawa hasil `.md`-nya untuk masuk ke Fase 2.

**Selesai Fase 1 bila**: status singkat unit & cache sudah ditampilkan, 1 blok tunggal `bash <<'EOF' ... EOF` yang zero-friction di `zsh` interaktif (siap 1× copy-paste → Enter tanpa komentar di luar heredoc) telah diberikan, dan prompt pendamping opsional (memakai `APP_INITIALS`) sudah disertakan.

---

## Fase 2 — Read-Only Analysis terhadap Output Dump & Sinkronisasi `rea-tracker`

1. Baca seluruh sumber yang tersedia:
   - File dump `.md` di `<WorkspaceRoot>/manual-dump/` (atau teks hasil paste pengguna).
   - Dokumen lokal (`docs`) yang terdaftar untuk unit tersebut pada `<BASE_PATH>`.
   - Catatan upstream di `<WorkspaceRoot>/re-study-notes/` bila sudah tersedia.
   - Catatan & JSON eksisting untuk unit target bila sudah ada (untuk proses *merge-first*).
2. Audit cakupan dump:
   - Jika pseudocode memanggil *callees* kritis yang belum tercakup dalam dump (atau muncul di `## Truncated Functions`), **jangan mengarang perilaku fungsi tersebut**. Catat di bagian **Unknowns**, dan siapkan 1 blok perintah dump lanjutan berbasis `addr:0x...` (merujuk `cli-template.md`).
3. Baca [evidence-ledger-template.md](../rea-tracker/references/evidence-ledger-template.md), lalu susun atau gabungkan (**merge-first**, jangan pernah menimpa `[EV-Uxx-NN]`, alamat, atau fakta lama) ke:
   - `<WorkspaceRoot>/re-study-notes/<UNIT>_<slug>.md` — wajib mengikuti format 7 bagian lengkap, memisahkan tegas **Observasi** (dengan alamat & `[EV-Uxx-NN]`), **Inferensi**, dan **Unknowns**, serta memakai format checkbox exact `- [x] L1` .. `- [x] L5` di Section 7.
   - `<WorkspaceRoot>/re-study-notes/evidence/<UNIT>_evidence.json` — tambahkan/rekonsiliasi array `evidence`, `functions`, `bug_surfaces`, `unknowns`, dan `gates_verified`.
   - Tandai gate `L1`–`L5` secara jujur hanya bila bukti di dump & dokumen lokal benar-benar memadai.
4. Sinkronkan progres ke `*_RE_Learning_Tracker.html`:
   - Secara default jalankan:
     ```bash
     python3 "<WorkspaceRoot>/re-study-notes/update_tracker.py" --unit <UNIT_ID> --gates <GATES> --note "<ringkasan temuan utama & Evidence ID>"
     ```
   - Jika pengguna meminta mode read-only murni tanpa memodifikasi tracker, **jangan jalankan** `update_tracker.py` — cukup berikan 1 baris perintah tersebut siap copy-paste.
   - Setelah update berhasil, jalankan ulang `inspect_tracker.py --workspace "<WorkspaceRoot>"` untuk memastikan `Drift Check: OK` dan membaca rekomendasi unit berikutnya.
5. Laporkan hasil dalam **Bahasa Indonesia**:
   - Ringkasan temuan arsitektur, tautan klik (`file://`) ke file catatan & JSON, status gate yang lulus, gap/Unknowns yang tersisa, dan persentase Global Mastery terbaru.
   - Langsung tawarkan blok skrip 1× copy-paste berikutnya (dump lanjutan `addr:0x...` bila masih ada gap kritis, atau skrip Fase 1 untuk unit rekomendasi selanjutnya bila gate unit sudah tercapai).

**Selesai Fase 2 bila**: ledger `.md` dan `evidence/*.json` tersimpan dengan benar (merge-first), tracker tersinkronisasi (atau perintah sync diberikan untuk mode read-only), dan langkah selanjutnya ditawarkan secara konkret.

---

## Aturan Kualitas & Batasan

1. **Fokus Pemahaman Arsitektur**: fokus pada alur kontrol, struktur data, kontrak ABI/IPC, transformasi/invarian, dan perilaku sistem terdokumentasi.
2. **Out-of-Scope Permanen**: kecualikan rutinitas lisensi, DRM, dan aktivasi; perlakukan internal pustaka pihak ketiga sebagai batas API eksternal.
3. **Anti-Recall**: selalu gunakan `APP_INITIALS` dari tracker dalam prompt pendamping (jangan sebut nama lengkap program/vendor), dan tarik seluruh kesimpulan murni dari isi dump serta dokumen lokal.
4. **Bahasa**: komentar panduan, output skrip, isi catatan studi, dan laporan ke pengguna wajib dalam **Bahasa Indonesia**.
5. **Zero-Friction Terminal UX (`zsh` macOS)**: seluruh skrip terminal yang dihasilkan wajib berupa **1 blok tunggal** yang dimulai tepat dengan `bash <<'EOF'` dan diakhiri tepat dengan `EOF` (tanpa komentar `#` di luar heredoc, `set -euo pipefail` di dalam heredoc), seluruh path/variabel sudah terisi konkret agar siap **1× copy-paste → Enter → langsung jalan** tanpa edit manual atau ubah `~/.zshrc`, dan diakhiri ringkasan ukuran file + perintah `pbcopy` siap pakai.
