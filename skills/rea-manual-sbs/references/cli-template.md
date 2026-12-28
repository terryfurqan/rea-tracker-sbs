# Template CLI 1× Copy-Paste (`rea-manual-sbs`)

Gunakan template ini di **Fase 1** agar pengguna cukup melakukan **1× copy-paste → Enter → langsung jalan** di terminal `zsh` interaktif macOS.
Seluruh nilai path (`GHIDRA_DIR`, `JDK21_HOME`, `GHIDRA_CACHE_DIR`, `BASE_PATH`, `WORKSPACE_ROOT`, `APP_INITIALS`) wajib diambil dari output:

```bash
python3 $HOME/.gemini/config/skills/rea-tracker/scripts/inspect_tracker.py --workspace "<WORKSPACE_ROOT>" --extract "<UNIT_SPEC>"
```

> **Aturan Zero-Friction `zsh` Interaktif macOS ("Manjakan User")**
> - **Wajib `bash <<'EOF' ... EOF`**: baris pertama blok yang ditempel pengguna **wajib** `bash <<'EOF'` dan baris terakhir **wajib** `EOF` (dengan `set -euo pipefail` di awal isi heredoc).
> - **Alasan teknis**: `zsh` interaktif macOS menonaktifkan `INTERACTIVE_COMMENTS` secara default. Dengan `bash <<'EOF' ... EOF`, `zsh` tidak akan mengurai komentar `# ... (...)`, karakter `===`, globbing, atau escape backslash, sekaligus menjaga tab terminal pengguna tetap aman jika terjadi error.
> - **Dilarang keras menaruh komentar `#` di luar heredoc `<<'EOF'`**.
> - **100% siap pakai (zero-edit)**: agen wajib mengisi konkret seluruh placeholder sebelum diberikan ke pengguna agar **1× copy-paste → Enter → langsung jalan** tanpa mengedit variabel, menghapus komentar, atau mengatur `~/.zshrc`. Bila beberapa dump dijalankan dalam satu batch, satukan ke **1 blok tunggal**, dan selalu akhiri dengan ringkasan ukuran file (`ls -lh`, `wc -l`) + perintah `pbcopy` siap pakai.

## 1. Template Utama — Ekstraksi Dump Unit (1 atau >1 Binary)

- Dibungkus `bash <<'EOF' ... EOF` (baris pertama `bash <<'EOF'`, baris terakhir `EOF`, `set -euo pipefail` di dalam heredoc) tanpa komentar di luar heredoc.
- Jika cache `<CACHE_ROOT>/<STEM>/<STEM>.gpr` **sudah ada**, skrip otomatis memakai `-process "<BIN_NAME>" -noanalysis -readOnly` (cepat, tanpa analisis ulang).
- Jika belum ada, skrip otomatis menjalankan `-import "<BIN_PATH>"` **1× saja** dan menyimpan proyek ke cache persisten.
- Anchor yang diawali tanda hubung `-` (mis. `--help`) wajib diberi prefix `str:` (contoh: `str:--help`) agar tidak dianggap flag CLI oleh `analyzeHeadless`.

```bash
bash <<'EOF'
set -euo pipefail

# === KONFIGURASI (diambil dari inspect_tracker.py) ===
export JAVA_HOME="<JDK21_HOME>"
export GHIDRA_INSTALL_DIR="<GHIDRA_DIR>"
export PATH="$JAVA_HOME/bin:$GHIDRA_INSTALL_DIR/support:$PATH"

SKILL_SCRIPTS="$HOME/.gemini/config/skills/rea-manual-sbs/scripts"
CACHE_ROOT="<GHIDRA_CACHE_DIR>"
OUT_DIR="<WORKSPACE_ROOT>/manual-dump"
mkdir -p "$CACHE_ROOT" "$OUT_DIR"

run_dump() {
  local bin_path="$1"
  local stem="$2"
  local out_md="$3"
  local max_funcs="$4"
  shift 4

  local bin_name proj_dir
  bin_name="$(basename "$bin_path")"
  proj_dir="$CACHE_ROOT/$stem"
  mkdir -p "$proj_dir"

  echo "=== [DUMP] $bin_name -> $(basename "$out_md") ==="
  if [[ -f "$proj_dir/$stem.gpr" ]]; then
    echo "Cache ditemukan ($proj_dir/$stem.gpr) -> mode cepat (-noanalysis -readOnly)"
    analyzeHeadless "$proj_dir" "$stem" \
      -process "$bin_name" -noanalysis -readOnly \
      -scriptPath "$SKILL_SCRIPTS" \
      -postScript DumpForLLM.java "$out_md" "$max_funcs" "$@"
  else
    echo "Cache belum ada -> import & analisis 1x ke $proj_dir"
    analyzeHeadless "$proj_dir" "$stem" \
      -import "$bin_path" \
      -scriptPath "$SKILL_SCRIPTS" \
      -postScript DumpForLLM.java "$out_md" "$max_funcs" "$@"
  fi
}

# === TARGET UNIT (ubah / gandakan baris run_dump bila >1 binary dalam 1 blok tunggal) ===
run_dump \
  "<BASE_PATH>/<REL_BIN_PATH>" \
  "<BIN_STEM>" \
  "$OUT_DIR/<UNIT_ID>_<SLUG>.md" \
  <MAX_FUNCS> \
  "<ANCHOR_1>" "<ANCHOR_2>" "<ANCHOR_3>"

# Contoh bila unit punya binary ke-2:
# run_dump \
#   "<BASE_PATH>/<REL_BIN_PATH_2>" \
#   "<BIN_STEM_2>" \
#   "$OUT_DIR/<UNIT_ID>_<SLUG>_<BIN_STEM_2>.md" \
#   <MAX_FUNCS> \
#   "<ANCHOR_A>" "<ANCHOR_B>"

echo ""
echo "=== RINGKASAN OUTPUT ==="
ls -lh "$OUT_DIR/<UNIT_ID>_<SLUG>"*.md
wc -l "$OUT_DIR/<UNIT_ID>_<SLUG>"*.md
echo ""
echo "Opsional (salin ke clipboard untuk LLM eksternal):"
echo "  pbcopy < \"$OUT_DIR/<UNIT_ID>_<SLUG>.md\""
EOF
```

> **Catatan penamaan output untuk >1 binary**: gunakan `<UNIT_ID>_<SLUG>.md` bila hanya 1 binary, atau `<UNIT_ID>_<SLUG>_<BIN_STEM>.md` bila unit memiliki beberapa binary agar tidak saling menimpa.

## 2. Kompatibilitas Cache Legacy (`manual-dump/ghidra_proj/`)

- Lokasi **default yang direkomendasikan** adalah `<GHIDRA_CACHE_DIR>/<stem>/` (biasanya `re-study-notes/.ghidra-cache/<stem>/`) karena terdeteksi otomatis oleh `inspect_tracker.py` dan kompatibel penuh dengan `rea-tracker`.
- Jika workspace sudah memiliki proyek Ghidra lama di `<WORKSPACE_ROOT>/manual-dump/ghidra_proj/<proj_name>.gpr`, agen dapat mengarahkan langsung ke sana agar tidak perlu mengimpor ulang binary besar:
  - Set `proj_dir="<WORKSPACE_ROOT>/manual-dump/ghidra_proj"` dan `stem="<proj_name>"` (nama file `.gpr` tanpa ekstensi), lalu tetap gunakan `-process "$bin_name" -noanalysis -readOnly`.
  - Cantumkan catatan di laporan bahwa proyek berada di cache legacy `manual-dump/ghidra_proj/` (belum masuk `.ghidra-cache/`).

## 3. Template Dump Lanjutan Berbasis Alamat (`addr:0x...`)

Gunakan saat analisis Fase 2 menemukan *callees* penting yang belum tercakup di dump pertama (atau ada fungsi di bagian `## Truncated Functions`).

```bash
bash <<'EOF'
set -euo pipefail

export JAVA_HOME="<JDK21_HOME>"
export GHIDRA_INSTALL_DIR="<GHIDRA_DIR>"
export PATH="$JAVA_HOME/bin:$GHIDRA_INSTALL_DIR/support:$PATH"

SKILL_SCRIPTS="$HOME/.gemini/config/skills/rea-manual-sbs/scripts"
PROJ_DIR="<GHIDRA_CACHE_DIR>/<BIN_STEM>"
OUT_MD="<WORKSPACE_ROOT>/manual-dump/<UNIT_ID>_<SLUG>_followup.md"
mkdir -p "$(dirname "$OUT_MD")"

echo "=== [FOLLOW-UP DUMP] <BIN_NAME> -> $(basename "$OUT_MD") ==="
analyzeHeadless "$PROJ_DIR" "<BIN_STEM>" \
  -process "<BIN_NAME>" -noanalysis -readOnly \
  -scriptPath "$SKILL_SCRIPTS" \
  -postScript DumpForLLM.java "$OUT_MD" <MAX_FUNCS> \
  "addr:0x<ADDR_1>" "addr:0x<ADDR_2>"

echo ""
echo "=== RINGKASAN OUTPUT ==="
ls -lh "$OUT_MD"
wc -l "$OUT_MD"
echo ""
echo "Opsional (salin ke clipboard untuk LLM eksternal):"
echo "  pbcopy < \"$OUT_MD\""
EOF
```

## 4. Template Mode Standalone (Opsional)

Hanya digunakan jika pengguna secara eksplisit meminta skrip tunggal yang berdiri sendiri tanpa bergantung pada folder `$HOME/.gemini/config/skills/rea-manual-sbs/scripts/`. Gunakan delimiter heredoc dalam yang berbeda (`JAVA`) agar tidak menutup heredoc luar `EOF`:

```bash
bash <<'EOF'
set -euo pipefail

export JAVA_HOME="<JDK21_HOME>"
export GHIDRA_INSTALL_DIR="<GHIDRA_DIR>"
export PATH="$JAVA_HOME/bin:$GHIDRA_INSTALL_DIR/support:$PATH"

CACHE_ROOT="<GHIDRA_CACHE_DIR>"
OUT_DIR="<WORKSPACE_ROOT>/manual-dump"
mkdir -p "$CACHE_ROOT" "$OUT_DIR"

# Tulis DumpForLLM.java langsung ke $OUT_DIR (delimiter JAVA != EOF)
cat <<'JAVA' > "$OUT_DIR/DumpForLLM.java"
// ... isi lengkap scripts/DumpForLLM.java ...
JAVA

run_dump() {
  local bin_path="$1"
  local stem="$2"
  local out_md="$3"
  local max_funcs="$4"
  shift 4

  local bin_name proj_dir
  bin_name="$(basename "$bin_path")"
  proj_dir="$CACHE_ROOT/$stem"
  mkdir -p "$proj_dir"

  echo "=== [DUMP STANDALONE] $bin_name -> $(basename "$out_md") ==="
  if [[ -f "$proj_dir/$stem.gpr" ]]; then
    analyzeHeadless "$proj_dir" "$stem" \
      -process "$bin_name" -noanalysis -readOnly \
      -scriptPath "$OUT_DIR" \
      -postScript DumpForLLM.java "$out_md" "$max_funcs" "$@"
  else
    analyzeHeadless "$proj_dir" "$stem" \
      -import "$bin_path" \
      -scriptPath "$OUT_DIR" \
      -postScript DumpForLLM.java "$out_md" "$max_funcs" "$@"
  fi
}

run_dump \
  "<BASE_PATH>/<REL_BIN_PATH>" \
  "<BIN_STEM>" \
  "$OUT_DIR/<UNIT_ID>_<SLUG>.md" \
  <MAX_FUNCS> \
  "<ANCHOR_1>" "<ANCHOR_2>"

echo ""
echo "=== RINGKASAN OUTPUT ==="
ls -lh "$OUT_DIR/<UNIT_ID>_<SLUG>"*.md
wc -l "$OUT_DIR/<UNIT_ID>_<SLUG>"*.md
echo ""
echo "Opsional (salin ke clipboard untuk LLM eksternal):"
echo "  pbcopy < \"$OUT_DIR/<UNIT_ID>_<SLUG>.md\""
EOF
```

## 5. Template Prompt Pendamping Ringkas (Opsional — untuk LLM Eksternal)

Wajib memakai `<APP_INITIALS>` saja (**anti-recall**, tanpa nama lengkap aplikasi/vendor):

```markdown
Analisis hasil static dump `<UNIT_ID> — <TITLE>` untuk target `<APP_INITIALS>` secara objektif HANYA dari isi file dump terlampir dan kutipan dokumen lokal (jangan mengandalkan memori/asumsi eksternal tentang software komersial apa pun).

Batasan ruang lingkup:
- Fokus pada arsitektur: alur kontrol, struktur data, kontrak ABI/IPC, transformasi/invarian, dan penanganan error.
- Abaikan / kecualikan komponen lisensi, DRM, aktivasi, dan internal pustaka pihak ketiga.

Format keluaran (Bahasa Indonesia):
1. Peta fungsi kunci & peran (nama + alamat entry point + callers/callees).
2. Ringkasan logika inti / pseudocode yang terverifikasi.
3. Pisahkan tegas: **Observasi** (sertakan alamat exact), **Inferensi**, dan **Unknowns**.
4. Daftar fungsi callee kritis (alamat `0x...`) yang perlu dump lanjutan jika masih belum tercakup.
```
