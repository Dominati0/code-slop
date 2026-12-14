# Panduan Code Slop untuk Pemula

Panduan berbahasa Indonesia untuk memasang, memakai, dan memahami Code Slop. Semua perintah sudah dicoba pada repo versi `main` per 11 Desember 2026.

## 1. Apa itu Code Slop

Code Slop adalah alat gratis dan open-source yang membaca kodemu lalu menunjukkan bagian yang bertele-tele, mubazir, tidak efisien, atau berisiko, lengkap dengan saran perbaikannya. Slogannya: *"Your code works. But is it good?"* Kodemu jalan, tapi apakah kodenya bagus?

Yang didukung saat ini: **Python, JavaScript, TypeScript, C, C++, Java, dan Go** (versi v0.3.0). Kode bisa diambil dari file, dari satu folder, atau langsung dari copy-paste.

**Istilah penting:**

- **Slop** artinya kode "asal jadi": kelihatan rapi dan panjang, tapi isinya banyak yang tidak perlu. Contohnya variabel yang tidak dipakai, loop yang cuma jalan sekali, atau banner komentar besar di atas fungsi satu baris.
- **Analisis statis** artinya Code Slop hanya *membaca* kode, tidak pernah *menjalankannya*. Jadi aman dipakai untuk kode siapa pun.
- **Finding** adalah satu temuan masalah, misalnya "variabel `x` tidak pernah dibaca".

**Filosofi Code Slop** (dari README repo):

1. **Tidak pernah memalsukan hasil.** Setiap angka di laporan dihitung dari kodemu sendiri.
2. **Lebih baik "unknown" daripada mengarang.** Kalau Code Slop tidak punya bukti cukup untuk menebak kecepatan sebuah fungsi (Big-O), ia menulis `unknown` beserta alasannya.
3. **Heuristik diberi label.** Setiap temuan punya tingkat keyakinan (*confidence*), jadi kamu tahu mana yang pasti dan mana yang dugaan.
4. **Tidak butuh AI dan internet.** Analisis berjalan penuh secara offline, tanpa API key. Fitur AI hanya tambahan opsional di web app.
5. **Bukan detektor "ini buatan AI".** Code Slop menilai *kualitas* kode, bukan *siapa* yang menulisnya. Kode buatan manusia juga bisa slop, dan kode buatan AI juga bisa bersih.

## 2. Memasang Code Slop di laptop teman (dari nol)

Pemasangan butuh tiga hal: **git** (untuk mengunduh kode), **uv** (pengelola Python yang juga mengunduh Python 3.11+ sendiri), dan **satu alias** supaya cukup mengetik `codeslop`. Internet hanya perlu saat pemasangan; setelah itu Code Slop jalan offline. Repo-nya publik di [github.com/Dominati0/code-slop](https://github.com/Dominati0/code-slop), jadi tidak perlu akun GitHub.

### Dasar Terminal dalam 1 menit

- Buka Terminal di Mac: tekan **Cmd + Spasi**, ketik `Terminal`, tekan Enter.
- Ketik perintah, lalu tekan **Enter** untuk menjalankannya.
- `~` artinya folder rumahmu (misalnya `/Users/nama`). `cd folder` artinya pindah ke folder itu. `pwd` menampilkan kamu sedang di folder mana. `ls` menampilkan isi folder.
- Tips: seret file dari Finder ke jendela Terminal, maka path lengkapnya langsung tertulis.

### macOS: langkah demi langkah

1. **Pasang git.** Ketik perintah ini. Kalau git belum ada, macOS akan menawarkan memasang *Command Line Developer Tools*; klik **Install** lalu tunggu selesai.

    ```bash
    git --version
    ```

2. **Pasang uv.** Salin satu baris ini ke Terminal (atau `brew install uv` kalau sudah punya Homebrew). Setelah selesai, **tutup Terminal lalu buka lagi**, supaya perintah `uv` dikenali.

    ```bash
    curl -LsSf https://astral.sh/uv/install.sh | sh
    ```

3. **Unduh Code Slop** ke folder rumah:

    ```bash
    cd ~
    git clone https://github.com/Dominati0/code-slop.git
    ```

4. **Pasang dependensinya.** Perintah ini mengunduh Python dan semua paket (termasuk Tree-sitter) ke dalam folder proyek:

    ```bash
    cd ~/code-slop
    uv sync
    ```

5. **Coba jalankan:**

    ```bash
    uv run codeslop --version
    uv run codeslop analyze examples/sloppy.c
    ```

6. **Buat alias** supaya bisa mengetik `codeslop` dari folder mana pun. Baris pertama menambahkan alias ke file `~/.zshrc` (pengaturan Terminal Mac), baris kedua langsung memuatnya:

    ```bash
    echo "alias codeslop='uv run --project ~/code-slop codeslop'" >> ~/.zshrc
    source ~/.zshrc
    ```

7. **Cek dari folder lain:**

    ```bash
    cd ~
    codeslop --version
    ```

**Memperbarui** ke versi terbaru kapan saja:

```bash
cd ~/code-slop && git pull
```

Alias memakai `uv run`, yang otomatis menyinkronkan paket baru setelah `git pull`.

### Windows (PowerShell)

Buka **PowerShell** dari menu Start.

1. Pasang git: `winget install --id Git.Git -e` (atau unduh dari git-scm.com). Tutup lalu buka lagi PowerShell.
2. Pasang uv:

    ```powershell
    powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
    ```

3. Unduh dan pasang:

    ```powershell
    cd ~
    git clone https://github.com/Dominati0/code-slop.git
    cd code-slop
    uv sync
    ```

4. PowerShell tidak memakai `alias` seperti Mac, jadi kita buat **fungsi** di profil. Buka profil dengan `notepad $PROFILE` (pilih **Yes** kalau ditanya membuat file baru), tempel baris ini, simpan, lalu buka PowerShell baru:

    ```powershell
    function codeslop { uv run --project "$HOME\code-slop" codeslop @args }
    ```

    Kalau PowerShell menolak menjalankan profil, jalankan sekali: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

### Linux

Sama persis dengan macOS, dengan dua perbedaan:

- Pasang git lewat pengelola paket, misalnya `sudo apt install git` (Ubuntu/Debian) atau `sudo dnf install git` (Fedora).
- Kebanyakan Linux memakai **bash**, jadi alias ditulis ke `~/.bashrc`, bukan `~/.zshrc`:

    ```bash
    echo "alias codeslop='uv run --project ~/code-slop codeslop'" >> ~/.bashrc
    source ~/.bashrc
    ```

Tidak yakin shell-mu apa? Ketik `echo $SHELL`. Kalau hasilnya berakhiran `zsh`, pakai `~/.zshrc`; kalau `bash`, pakai `~/.bashrc`.

## 3. Pemakaian sehari-hari

Semua pemakaian berawal dari satu perintah: `codeslop analyze <sumber>`. Sumbernya bisa satu file, satu folder, atau `-` yang artinya "baca dari input yang dialirkan" (misalnya dari clipboard).

### Menganalisis satu file

```bash
codeslop analyze tugas.c                 # laporan ringkas
codeslop analyze tugas.c --explain       # kode beranotasi + alasan + saran perbaikan
codeslop analyze tugas.c -c              # (--show-code) kodemu dengan baris bermasalah ditandai
codeslop analyze tugas.c -c --full-code  # tampilkan semua baris, tanpa menyembunyikan bagian bersih
codeslop analyze tugas.c --learn         # mode belajar: konsep + latihan untuk tiap jenis temuan
codeslop analyze tugas.c --fix           # perbaiki otomatis yang aman (tampilkan diff, lalu tanya dulu)
codeslop analyze tugas.c --fix --yes     # langsung tulis perbaikannya tanpa bertanya
```

### Di VS Code

Ada ekstensi VS Code di folder `apps/vscode`: tanda ▶ dan ✓ muncul langsung di samping nomor baris, temuan diberi garis bergelombang, dan perbaikan otomatis bisa dipakai lewat ikon lampu (Cmd+. di macOS). Cara pasang:

```bash
code --install-extension codeslop-0.1.0.vsix
```

Kalau `codeslop` dipasang lewat `uv` dari folder repo, buka Settings VS Code, cari "codeslop", isi `codeslop.command` dengan `uv` dan `codeslop.commandArgs` dengan `["run", "--project", "/Users/NAMAMU/code-slop", "codeslop"]`. Untuk penjelasan konsep berbahasa Indonesia di setiap temuan, isi `codeslop.learn` dengan `id`.

### Mode belajar

```bash
codeslop analyze tugas.c --learn --lang id
```

Untuk setiap jenis temuan, Code Slop menjelaskan konsepnya dalam 2–3 kalimat dan memberi satu latihan kecil (kode untuk ditulis ulang). Kunci jawabannya dikumpulkan di bagian paling akhir, jadi coba kerjakan dulu sebelum melihatnya. Supaya tidak perlu mengetik `--lang id` setiap kali, tambahkan `export CODESLOP_LANG=id` ke file `~/.zshrc` (macOS) atau `~/.bashrc` (Linux).

### Perbaikan otomatis

`--fix` hanya memperbaiki hal yang pasti aman, misalnya `scanf("%s", nama)` menjadi `scanf("%49s", nama)` untuk `char nama[50]`. Sebelum menulis, Code Slop menunjukkan perubahannya (baris `-` yang lama, `+` yang baru) dan bertanya dulu. Daftar lengkapnya ada di [fixes.md](fixes.md).

Mau bukti bahwa perbaikannya memang lebih cepat? Tambahkan `--prove`. Untuk program C, beri input yang cukup besar lewat file, supaya perbedaannya terlihat:

```bash
codeslop analyze tugas.c --fix --prove --prove-input input_besar.txt
```

Code Slop akan meng-compile versi lama dan versi yang sudah diperbaiki, menjalankan keduanya dengan input yang sama, lalu menunjukkan berapa kali lebih cepat dan apakah outputnya tetap sama.

Bahasanya dikenali dari ekstensi file: `.py`, `.js`, `.ts`, `.c`, `.h`, `.cpp`, `.hpp`, dan sejenisnya. Kalau file ada di folder lain, tulis path-nya (`codeslop analyze ~/Documents/kuliah/tugas.c`) atau seret file dari Finder ke Terminal.

### Menganalisis satu folder

```bash
codeslop analyze ~/Documents/kuliah/praktikum3
```

Code Slop mencari semua file Python, JS/TS, C, dan C++ di folder itu beserta subfoldernya. Folder seperti `node_modules`, `.venv`, `build`, `dist`, dan folder tersembunyi dilewati. Di akhir ada tabel **Summary** berisi skor tiap file dan rata-ratanya.

### Menganalisis kode hasil copy-paste

Pola ini paling berguna untuk kode dari chat, soal, atau teman:

1. **Copy dulu kodenya** (Cmd + C) dari mana saja.
2. **Baru** ketik perintah ini di Terminal (ketik sendiri, jangan di-copy, lihat peringatan di bawah):

    ```bash
    pbpaste | codeslop analyze - --language c --explain
    ```

`pbpaste` mengeluarkan isi clipboard Mac, tanda `|` (pipe) mengalirkannya ke Code Slop, dan `-` artinya "baca dari aliran itu". Karena tidak ada nama file, bahasanya harus disebut dengan `--language` (atau `-l`): `python`, `javascript`, `typescript`, `c`, atau `cpp`. Tanpa `--language`, Code Slop menganggapnya Python.

**Kesalahan paling umum:** meng-copy *perintahnya* dari panduan ini, lalu menjalankannya. Akibatnya clipboard berisi teks perintah itu sendiri, dan Code Slop menganalisis `pbpaste | codeslop analyze ...` sebagai kode C. Hasilnya:

```text
Syntax error at line 1, column 1: unexpected `pbpaste | codeslop analyze - -`
No analysis was possible. Fix the syntax error and run again.
```

Solusinya: copy kodenya *setelah* perintah tersalin, atau tekan panah atas di Terminal untuk memanggil perintah yang sama tanpa meng-copy ulang.

**Padanan di sistem lain:**

| Sistem | Perintah |
| --- | --- |
| macOS | `pbpaste \| codeslop analyze - -l c --explain` |
| Windows (PowerShell) | `Get-Clipboard \| codeslop analyze - -l c --explain` |
| Linux (X11) | `xclip -selection clipboard -o \| codeslop analyze - -l c --explain` |
| Linux (Wayland) | `wl-paste \| codeslop analyze - -l c --explain` |

Di Linux, `xclip` atau `wl-paste` mungkin perlu dipasang dulu (`sudo apt install xclip` atau `sudo apt install wl-clipboard`). Cara lain yang berlaku di mana saja: simpan kode ke file, lalu analisis file itu.

### Membaca laporan

Contoh potongan laporan untuk file latihan `tests/fixtures/c/enterprise.c` di repo:

```text
Quality score   42.1 / 100
the lower of dimension average 86.8 and issue bound 42.1 (100 − 57.9 finding
points per 100 code lines)

  Efficiency       ████████████████████  100  ×0.20
  Redundancy       ████████████░░░░░░░░   58  ×0.15
  Simplicity       ███████████████░░░░░   73  ×0.10
  ...
Findings (26: 6 medium, 20 low)
medium │   93 │ CS018 │ The loop on line 93 runs exactly once.
```

Urutan bacanya:

1. **Quality score (0–100).** Makin tinggi makin baik. Sebagai patokan, kode C/C++ asli dari berbagai proyek yang diuji pengembang punya median sekitar 94, sedangkan file "enterprise" di atas hanya 42,1.
2. **Tujuh dimensi:** Efficiency, Complexity, Redundancy, Readability, Maintainability, Simplicity, Reliability, masing-masing dengan bobotnya (×0.20 dan seterusnya).
3. **Tabel Functions:** tiap fungsi dengan *CC* (cyclomatic complexity, jumlah jalur percabangan), kedalaman *nesting*, dan perkiraan waktu/memori (Big-O). `(est.)` artinya perkiraan; `unknown` artinya buktinya tidak cukup.
4. **Findings:** tingkat keparahan (`low`, `medium`, `high`), nomor baris, kode aturan (misalnya `CS018`), dan pesannya. Daftar semua aturan: `codeslop rules`.
5. **Done right:** hal yang sudah benar (khusus C/C++), tidak memengaruhi skor.

Kalau ada, laporan ditutup dengan tabel **AI-style signals**: pola gaya yang sering muncul di kode buatan AI, misalnya `AIS003` untuk struct atau class bernama "Manager" yang isinya sedikit. Tabel ini heuristik, tidak memengaruhi skor, dan selalu disertai penegasan bahwa Code Slop tidak bisa tahu siapa atau apa yang menulis kodenya. Penjelasan lengkapnya ada di bagian 5.

### Tanda ▶ dan ✓ di kode beranotasi

Dengan `--explain` atau `-c`, kodemu ditampilkan dengan nomor baris:

- **▶** di baris yang perlu diperbaiki, diikuti kode aturan, pesan, dan baris `fix:` berisi saran.
- **│** menandai baris lanjutan dari blok yang sama.
- **^^^** menunjuk kolom persis untuk temuan satu baris.
- **✓** hijau: fungsi tanpa temuan, atau praktik baik yang terbukti (kode `GPxxx`, misalnya pointer `const` atau `malloc` yang dicek NULL).
- **⋮** menandai bagian bersih yang disembunyikan di file lebih dari 60 baris (pakai `--full-code` untuk melihat semua).

```text
  49 ▶     if (number == number) {
     │         ^^^^^^^^^^^^^^^^
     │     └ LOW CS019 `number == number` compares a value with itself: it is
           true unless the value is NaN.
     │       fix: If this is a NaN check, write `!isnan(number)`; otherwise
             remove the comparison.
```

### Perintah lain yang berguna

```bash
codeslop analyze tugas.c --format json      # laporan JSON di layar
codeslop analyze src/ -o laporan.json       # laporan biasa + simpan JSON ke file
codeslop analyze src/ --fail-under 80       # gagal (exit 1) jika ada file di bawah 80
codeslop analyze src/ --fail-on high        # gagal jika ada temuan high
codeslop rules                              # daftar semua aturan
codeslop bench lambat.py -F dedupe --against cepat.py   # ukur dua versi fungsi Python
codeslop bench lambat.c --against cepat.c                # ukur dua versi program C/C++
```

`codeslop bench` adalah satu-satunya fitur yang *menjalankan* kode, di proses terpisah yang dibatasi. Untuk Python yang diukur satu fungsi; untuk C dan C++ yang diukur seluruh program. Program di-compile sekali (`-O0`, seperti build lab biasa; ubah dengan `--opt 2`), lalu dijalankan beberapa kali (`--runs`, bawaan 5) untuk tiap ukuran input. Input dibuat otomatis lewat stdin: baris pertama `n`, baris kedua `n` angka (atau kata, dengan `--input "list[str]"`). Kalau programmu butuh format input lain, siapkan file sendiri: `--stdin kecil.txt --stdin besar.txt`. Hasilnya: waktu median, memori puncak program, apakah kedua versi mencetak output yang sama, dan perkiraan pertumbuhan waktu (n^k).

### Mode watch: analisis otomatis tiap kali menyimpan

```bash
codeslop analyze tugas.c --watch            # biarkan terminal terbuka, lalu edit dan simpan tugas.c
codeslop analyze src/ -w --show-code        # satu folder: hanya file yang disimpan yang dianalisis ulang
```

Setiap kali file disimpan, laporan baru muncul bersama perubahan skornya, misalnya `tugas.c  72.0 → 85.5  +13.5`. Tekan Ctrl+C untuk berhenti. Bisa digabung dengan `--explain`, `--show-code`, `--learn`, `--record` dan `--html`.

### Laporan HTML untuk dosen atau asisten lab

```bash
codeslop analyze tugas.c --html laporan.html --title "Nama — Tugas 3" --lang id
```

Hasilnya satu file HTML yang berdiri sendiri: bisa dibuka tanpa internet, dikirim lewat e-mail, diunggah ke LMS, atau dicetak/disimpan sebagai PDF dari browser (satu file per halaman). Isinya ringkasan skor, skor per dimensi, metrik, perkiraan kompleksitas tiap fungsi, semua temuan beserta sarannya, hal yang sudah baik, dan kode dengan baris bermasalah ditandai. Kalau file itu punya riwayat skor, grafik perkembangannya ikut ditampilkan.

### Riwayat skor per file atau per tugas

```bash
codeslop analyze tugas.c --record --tag tugas-3    # catat skor kali ini
codeslop history                                   # semua file: skor awal, terakhir, terbaik, perubahan, tren
codeslop history tugas.c                           # setiap catatan untuk satu file
codeslop history --tag tugas-3                     # hanya tugas-3
```

Riwayat disimpan di `.codeslop/history.jsonl` di folder tempat perintah dijalankan, dan tidak dikirim ke mana pun. Menjalankan `--record` pada kode yang belum berubah tidak menambah catatan baru, jadi grafiknya hanya bergerak saat kodenya memang berubah.

### Exit code

Setiap perintah mengembalikan angka yang bisa dilihat dengan `echo $?` tepat setelahnya. Berguna untuk skrip dan CI.

| Kode | Arti |
| --- | --- |
| 0 | Analisis selesai, tidak ada quality gate yang gagal |
| 1 | Quality gate gagal (`--fail-under` atau `--fail-on`) |
| 2 | Salah pemakaian atau input: file tidak ada, bahasa tidak didukung, file terlalu besar |
| 3 | Ada file dengan syntax error sehingga tidak bisa dianalisis |
| 4 | `bench`: kode gagal di sandbox (atau program C/C++ crash atau melewati batas), atau dua versi memberi hasil berbeda |

## 4. Bagaimana Code Slop dibangun

Code Slop dibangun di sekitar satu **mesin analisis bersama** (`codeslop_engine`). CLI, API, dan web app hanya menampilkan hasil mesin itu, jadi ketiganya selalu memberi skor yang sama untuk kode yang sama.

### Arsitektur

```text
           ┌──────────┐     ┌──────────────┐
  user ──▶ │ CLI      │     │ Web (React)  │
           └────┬─────┘     └──────┬───────┘
                │ import           │ HTTP /api/v1
                │            ┌─────▼───────┐
                │            │ API FastAPI │──▶ AI opsional, benchmark sandbox
                │            └─────┬───────┘
                ▼                  ▼ import
           ┌─────────────────────────────┐
           │ codeslop_engine             │
           │ parser → rules → metrics →  │
           │ scoring → AnalysisReport    │
           └─────────────────────────────┘
```

| Bagian | Folder di repo | Isinya |
| --- | --- | --- |
| Mesin | `packages/engine/` | Parsing, aturan, metrik, skor. Tanpa dependensi wajib, jadi bisa dipakai di mana saja. |
| CLI | `apps/cli/` | Perintah `codeslop` (Typer + Rich). Hanya menampilkan, tidak menganalisis sendiri. |
| API | `services/api/` | Server FastAPI yang memanggil mesin untuk web app. |
| Web app | `apps/web/` | React + TypeScript + editor Monaco. Hanya bicara ke API. |
| AI | `packages/ai/` | Opsional: penjelasan dan usulan perbaikan oleh Claude atau model lain. |
| Benchmark | `packages/bench/` | Menjalankan fungsi Python di proses terpisah yang dibatasi. |

### Alur kerja mesin

1. **Parsing.** Bahasa dikenali dari ekstensi file. Python dibaca dengan modul `ast` bawaan Python, yang persis dan gratis. JavaScript, TypeScript, C, dan C++ dibaca dengan **Tree-sitter**, parser yang mengubah teks kode menjadi pohon sintaks. Syntax error dilaporkan rapi, bukan membuat program crash. C/C++ dibaca tanpa preprocessor, jadi makro yang tidak terbaca dilewati dan dicatat, bukan ditebak.
2. **Aturan (rules).** Ada 60 aturan, `CS001` sampai `CS057` dan `CS064` sampai `CS066`. Setiap aturan didefinisikan sekali (id, nama, dimensi, alasan), lalu tiap bahasa hanya menerapkan aturan yang masuk akal untuknya: 32 aturan untuk Python, 24 untuk JS/TS, 39 untuk C, 43 untuk C++.
3. **Metrik.** Jumlah baris, cyclomatic complexity (McCabe), kedalaman nesting, Halstead volume, maintainability index, dan perkiraan Big-O.
4. **Skor.** Temuan dan metrik diubah menjadi tujuh skor dimensi dan satu skor total. Setiap poin yang dipotong dicatat penyebabnya.
5. **Laporan.** Hasil akhirnya satu `AnalysisReport`. Bentuk JSON-nya sama persis di CLI dan API.

### Rumus skor

Skor dihitung tanpa AI, murni dari temuan dan metrik:

```text
overall = min(dimension_average, issue_bound)
```

- **dimension_average** adalah rata-rata berbobot tujuh dimensi: Efficiency 0,20, lalu Complexity, Redundancy, Readability, Maintainability masing-masing 0,15, dan Simplicity serta Reliability masing-masing 0,10. Skor tiap dimensi = 100 dikurangi potongannya.
- Potongan per temuan = poin keparahan × confidence ÷ faktor ukuran. Poinnya: info 2, low 6, medium 12, high 20. Faktor ukuran = √(baris kode ÷ 100), minimal 1, supaya file besar tidak dihukum hanya karena panjang.
- **issue_bound** = 100 dikurangi "kepadatan temuan": total poin semua temuan per 100 baris kode.

Kenapa ada issue_bound? Dulu skor hanya rata-rata dimensi. File `enterprise.c` dengan 26 temuan dalam 269 baris tetap dapat 86,8, karena temuannya menumpuk di dua-tiga dimensi saja. Dengan issue_bound, skornya turun ke 42,1, lebih rendah dari semua 157 file C/C++ asli yang diuji pengembang. Detail lengkap: [scoring.md](scoring.md).

### Nilai "unknown" yang jujur

Perkiraan Big-O hanya diberikan kalau ada bukti statis. Code Slop menulis `unknown` beserta alasan untuk loop `while` (jumlah putarannya tidak bisa dipastikan), rekursi, pemanggilan fungsi dari file lain, dan makro C. Contohnya di `enterprise.c`: fungsi `perform_multiplication` dapat `unknown` karena memakai `while`, dan `main` ikut `unknown` karena memanggilnya. Setiap metrik juga diberi label *measured* (diukur), *estimated* (diperkirakan), atau *unknown*.

### Fase pengembangan

| Fase | Isi | Status |
| --- | --- | --- |
| 1 | Fondasi: monorepo, paket mesin, API, kerangka web, tes, CI | selesai |
| 2 | Analisis statis Python: parsing, kompleksitas, redundansi, temuan, skor | selesai |
| 3 | CLI: `codeslop analyze`, laporan terminal, output JSON | selesai |
| 4 | Web app: landing page, analyzer Monaco, dashboard, laporan | selesai |
| 5 | Integrasi AI: penjelasan dan usulan optimasi | selesai |
| 6 | Benchmark: ukur waktu dan memori di sandbox | selesai |
| 7 | Rilis v0.1.0 | selesai |
| 8 | JavaScript, TypeScript, C, dan C++ lewat Tree-sitter (v0.2.0) | selesai |
| 9 | Java dan Go, aturan lab C, `--fix`, `--prove`, mode belajar, `--watch`, laporan HTML, ekstensi VS Code, web app di browser (v0.3.0) | selesai |

Setelah v0.2.0 ditambahkan: laporan "Done right" untuk C/C++, kode beranotasi di `--explain` dan `--show-code`, aturan baru untuk kode yang "tidak melakukan apa-apa" (CS018–CS030), dan issue_bound pada skor. Rilis v0.1.0, v0.2.0, dan v0.3.0 sudah ada di halaman Releases GitHub; v0.3.0 juga membawa file `.vsix` untuk VS Code. Yang direncanakan berikutnya: Optimization Lab, fitur AI, dan benchmark untuk bahasa selain Python, serta publikasi ke PyPI.

Pada 11 Desember 2026 masuk tambahan besar: **korpus slop** berisi 39 pasangan kode slop dan versi bersihnya, 13 aturan baru (`CS031`–`CS043`), dan 13 **sinyal gaya AI** (`AIS001`–`AIS013`) yang tampil di CLI tanpa butuh AI. Semuanya dijelaskan di bagian 5.

Pada 13 Desember 2026 pelajarannya dilanjutkan: 3 aturan baru (`CS064`–`CS066`), 2 sinyal baru (`AIS014`, `AIS015`), `AIS013` kini juga membaca JavaScript/TypeScript, dan `AIS007` dipersempit supaya tidak berisik. Korpus bertambah jadi 48 pasangan. Semua dikalibrasi pada 19.214 file nyata dengan `benchmarks/real_world.py` (lihat bagian 5).

### Menjalankan web app di laptop sendiri

Web app butuh dua jendela Terminal. Jendela kedua butuh Node.js (`brew install node` atau dari nodejs.org).

```bash
# Terminal 1: API di port 8000
cd ~/code-slop
uv run uvicorn codeslop_api.main:app --reload

# Terminal 2: web app di http://localhost:5173
cd ~/code-slop/apps/web
npm install
npm run dev
```

Repo juga sudah menyiapkan Dockerfile dan tombol deploy Render untuk versi online, tetapi alamat publiknya belum tersedia.

## 5. Belajar pola kode "ala AI"

Kode yang sering disebut "AI slop" punya ciri yang bisa dikenali: terlalu banyak lapisan, nama yang megah, pengecekan berlapis, dan variabel perantara yang tidak perlu. Ciri-ciri ini adalah **sinyal gaya, bukan bukti**. Manusia juga menulis kode seperti ini, dan AI juga bisa menulis kode bersih. Code Slop tidak pernah menyatakan siapa penulis sebuah kode.

### Apa kata penelitian

- GitClear menganalisis 211 juta baris kode dan menemukan blok kode duplikat (5 baris atau lebih) naik 8 kali lipat selama 2024. Untuk pertama kalinya, baris hasil copy-paste lebih banyak daripada baris yang direfaktor ([DevClass, Feb 2025](https://www.devclass.com/ai-ml/2025/02/20/ai-is-eroding-code-quality-states-new-in-depth-report/1626250)).
- Zhu, Tsantalis, dan Rigby (Concordia University) menemukan *Long Method* sebagai code smell paling umum pada kode buatan LLM, dan makin besar kodenya makin banyak smell arsitekturnya ([arXiv 2605.02741](https://arxiv.org/html/2605.02741v1)).
- Sabra dkk. menguji 4.442 tugas Java dari lima LLM dengan SonarQube: kodenya lulus tes tetapi tetap membawa bug, celah keamanan, dan code smell. Lulus tes bukan jaminan kualitas ([arXiv 2508.14727](https://arxiv.org/abs/2508.14727)).
- Suh dkk. menguji detektor "kode buatan AI": akurasinya rata-rata sekitar 48–57%, hampir sama dengan menebak koin ([arXiv 2411.04299](https://arxiv.org/html/2411.04299v1)). Inilah alasan Code Slop menilai kualitas, bukan menebak penulis.

### Studi kasus: kalkulator "enterprise"

File `tests/fixtures/c/enterprise.c` di repo adalah jawaban sebuah AI ketika diminta "tulis kode paling slop yang kamu bisa". Programnya cuma menjumlah, mengurangi, dan mengalikan empat pasang angka, tetapi ditulis dalam 269 baris kode, 13 fungsi, dan 4 struct. Coba sendiri:

```bash
codeslop analyze ~/code-slop/tests/fixtures/c/enterprise.c --explain
```

Potongan yang paling khas:

```c
/*
    MAXIMUM ENTERPRISE MATHEMATICAL PROCESSING SYSTEM
    VERSION: 9000.0
    ARCHITECTURE: EXTREMELY SCALABLE
*/

/* ================= MATHEMATICAL ENGINE ================= */

double perform_addition(double a, double b) {
    double temporary_value_one = a;
    double temporary_value_two = b;
    double intermediate_result = 0;
    double final_result = 0;
    int iteration;

    for (iteration = 0; iteration < 1; iteration++) {
        intermediate_result = temporary_value_one + temporary_value_two;
    }
    final_result = intermediate_result;
    return final_result;
}
```

Belasan baris untuk `a + b`. Sebelum aturan CS018–CS030 ditambahkan, file ini masih mendapat skor 97,4. Sekarang skornya 42,1 dengan 26 temuan.

### Katalog pola dan apa yang dideteksi

| Pola | Contoh di enterprise.c | Code Slop | Status |
| --- | --- | --- | --- |
| Banner "enterprise" di atas tiap fungsi | `/* ===== VALIDATION ENGINE ===== */`, 10 banner | CS021 `banner-comments` | Terdeteksi (juga tampil sebagai sinyal) |
| Nama generik atau megah (Manager, Engine, Enterprise, Universal) | struct `ConfigurationManager`, `HistoryManager` | AIS003 `generic-class-names`, AIS012 `grandiose-names` | Sinyal heuristik, tidak masuk skor |
| Kerangka yang tidak dipakai (*overengineering*) | struct `NumberData`, makro `SYSTEM_VERSION`, `ENTERPRISE_MODE`, fungsi `format_result` | CS026 `unused-definition` | Terdeteksi (fungsi non-static: confidence 0,6) |
| Konfigurasi dibuat lalu tidak dibaca | `configuration = initialize_configuration();` | CS001 `unused-variable` | Terdeteksi |
| `#include` berlebih | `<math.h>`, `<stdlib.h>` | CS025 `unused-include` | Terdeteksi (C) |
| Variabel perantara bertele-tele | `temporary_value_one = a`, `final_result` lalu `return` | CS023 `redundant-temporary` | Terdeteksi (semua bahasa) |
| Loop palsu yang jalan sekali | `for (iteration = 0; iteration < 1; ...)`, `while (counter < 1)` | CS018 `single-iteration-loop` | Terdeteksi |
| Pertahanan berlapis yang mubazir | `if (number == number)`, `is_valid = 0` di tiap `else` | CS019, CS022 | Terdeteksi |
| `if` bersarang yang bisa digabung | `if (validate_number(a)) { if (validate_number(b)) ...` | CS020 `collapsible-if` | Terdeteksi |
| Validasi ulang yang sudah divalidasi pemanggil | `perform_subtraction` mengecek lagi angka dari `execute_operation` | — | Tidak dideteksi (antar fungsi) |
| Fungsi "verifikasi" yang menghitung ulang | `verify_calculation` menghitung `a + b` lagi | CS012 (hanya bagian `return 1/0`) | Sebagian |
| Loop yang tidak berpengaruh | loop `temporary_number` di `main` | CS024 `loop-without-effect` | Terdeteksi |
| Buffer perantara | `sprintf` ke `temporary_buffer` lalu `strcpy` | CS027, plus CS028 (tidak aman) | Terdeteksi |
| Fungsi "orchestrator" raksasa | `execute_operation` 70 baris, `main` 78 baris | CS015 `long-function` (CS004 dan CS005 bila nesting atau percabangan melewati batas) | Terdeteksi |
| Wrapper yang hanya meneruskan parameter | `def add(a, b): return plus(a, b)` | CS011 `trivial-wrapper` | Terdeteksi untuk Python dan JS/TS |
| Kode duplikat hasil copy-paste | blok yang diulang di beberapa tempat | CS003 (ekspresi duplikat, Python) | Sebagian |
| Komentar yang mengulang isi kode | `# Increment the count` di atas `count += 1` | AIS001 `restating-comments` | Sinyal heuristik, tidak masuk skor |

**Terdeteksi** artinya aturan statis (`CSxxx`) dengan bukti di kode dan confidence yang tercatat; aturan inilah yang memotong skor. **Sinyal heuristik** (`AISxxx`) adalah pola gaya yang tidak bisa dibedakan dengan pasti dari kode yang wajar, jadi hanya ditampilkan di tabel "AI-style signals" dan tidak pernah memotong skor. Untuk `enterprise.c`, tabel itu menulis `some signals` dari AIS003, CS021, dan CS023. Daftar lengkap aturan: [rules.md](rules.md); sinyal: [ai-style.md](ai-style.md).

### Korpus slop: 48 contoh berpasangan

Folder `tests/fixtures/slop-corpus/` berisi 48 pasangan file: versi slop dan versi bersihnya, untuk Python (19), JavaScript (12), C (7), C++ (6), dan TypeScript (4). Setiap entri di `corpus.json` mencatat kenapa kodenya slop, cara memperbaikinya, dan cara Code Slop mendeteksinya: 36 lewat aturan, 10 hanya lewat sinyal heuristik, dan 2 hanya terlihat di perkiraan Big-O. Daftarnya yang mudah dibaca ada di [README korpus](../tests/fixtures/slop-corpus/README.md). Untuk menilai seluruh korpus sekaligus:

```bash
cd ~/code-slop
uv run python benchmarks/slop_corpus.py
```

Hasil saat ini: rata-rata skor versi slop 86,1 dan versi bersih 99,8. Sebanyak 40 dari 48 versi slop punya minimal satu temuan; sisanya adalah pola yang memang hanya bisa jadi sinyal.

### Aturan baru dari korpus (CS031–CS043, CS064–CS066)

| Aturan | Nama | Bahasa | Yang ditangkap |
| --- | --- | --- | --- |
| CS031 | `placeholder-code` | semua | Komentar yang mengaku kodenya cuma contoh: "In a real application, you would…", "for demonstration purposes", "replace with actual…" |
| CS032 | `useless-catch` | Python, JS/TS, C++ | `try` yang semua handler-nya hanya melempar ulang error yang sama |
| CS033 | `strlen-in-loop-condition` | C, C++ | `strlen(s)` di kondisi loop, sehingga panjang string dihitung ulang tiap putaran |
| CS034 | `list-as-queue` | Python | `xs.pop(0)` atau `xs.insert(0, v)` di dalam loop; pakai `collections.deque` |
| CS035 | `sort-for-min-max` | Python | `sorted(xs)[0]` atau `sorted(xs)[-1]`; cukup `min` atau `max` |
| CS036 | `spread-accumulator` | JS/TS | `reduce` yang menyalin accumulator tiap langkah (`{ ...acc, [k]: v }`) |
| CS037 | `needless-copy` | C++ | `std::string` atau container diterima by value padahal hanya dibaca |
| CS038 | `endl-in-loop` | C++ | `std::endl` di dalam loop, yang mem-flush output tiap baris; pakai `'\n'` |
| CS039 | `redundant-null-check` | C, C++ | `if (p) free(p);` atau `if (p != nullptr) delete p;`: `free` dan `delete` sudah aman untuk NULL |
| CS040 | `unused-import` | Python | Import di tingkat modul yang tidak pernah dipakai |
| CS041 | `redundant-conversion` | Python | Konversi ke tipe yang sudah dimiliki: `int(len(x))`, `list(sorted(x))`, `str(f"…")` |
| CS042 | `async-callback-not-awaited` | JS/TS | Fungsi `async` di dalam `.forEach(...)`, yang tidak menunggu hasilnya |
| CS043 | `request-without-timeout` | Python | `requests.get(...)` dan sejenisnya tanpa `timeout=`, sehingga bisa menggantung selamanya |
| CS064 | `elided-code` | semua | Komentar pengganti kode yang dipotong: `# ... existing code ...`, `// ... rest of the implementation`, `/* ... other methods ... */`. Biasanya muncul saat potongan jawaban chat ditempel utuh, dan kode yang diwakilinya ikut hilang |
| CS065 | `placeholder-credential` | semua | Rahasia palsu di kode: `"your_api_key_here"`, `"<your token>"`, `"sk-xxxx"`. Program gagal saat dipakai, dan "perbaikan" termudahnya malah menaruh kunci asli di git |
| CS066 | `redundant-length-guard` | Python, JS/TS | `if len(xs) > 0:` yang isinya hanya loop atas `xs`: loop atas list kosong memang tidak jalan sama sekali |

Selain itu, CS023 (variabel yang hanya disimpan untuk di-`return`) kini juga berlaku untuk Python dan JS/TS, dan CS008 juga menangkap `.count()` dan `.index()` pada list di dalam loop.

### Aturan untuk tugas lab C (CS044–CS057)

Kesalahan yang paling sering muncul di tugas lab pemrograman C: pointer, array 1D dan 2D, `scanf`, memori, dan file. Sama seperti aturan C lainnya, aturan ini hanya bicara kalau buktinya ada di file itu sendiri, dan sudah diuji pada 84 file tugas lab sungguhan serta ribuan file C/C++ open source supaya tidak salah tandai. Jalankan `codeslop analyze tugas.c --learn` untuk penjelasan dan latihan dalam bahasa Indonesia, dan `--fix` untuk perbaikan otomatis (ditandai *fix*).

| Aturan | Nama | Yang ditangkap |
| --- | --- | --- |
| CS044 | `array-index-out-of-bounds` | Indeks di luar array: `for (i = 0; i <= N; i++) a[i]` untuk `int a[N]`, `for (i = 1; i <= 5; i++)` untuk `a[5]`, `m[i][j]` dengan `j <= 4` untuk `m[3][4]`, atau `a[5]` langsung |
| CS045 | `uninitialized-variable` | Variabel atau array penghitung dibaca sebelum diberi nilai: `int sum; sum += x;`, `int cnt[26]; cnt[c]++;`, `int *p; *p = 1;` |
| CS046 | `format-argument-mismatch` | `scanf("%d", n)` tanpa `&` (*fix*), `%f` untuk `double` di `scanf` (harus `%lf`, *fix*), `scanf("%s", &nama)` (*fix*), `printf("%d", &x)` (*fix*), `%d` untuk `double` dan sebaliknya |
| CS047 | `resource-leak` | `malloc` tanpa `free`, `fopen` tanpa `fclose` |
| CS048 | `return-local-address` | Mengembalikan alamat variabel atau array lokal (`return buf;`) |
| CS049 | `sizeof-array-parameter` | `sizeof(a) / sizeof(a[0])` untuk parameter `int a[]`, yang sebenarnya pointer |
| CS050 | `string-compared-with-operator` | `if (s == "ya")`: membandingkan alamat, bukan isi string; pakai `strcmp` (*fix*) |
| CS051 | `assignment-in-condition` | `if (x = 5)`: menyimpan, bukan membandingkan (*fix*: `==`) |
| CS052 | `integer-division` | `double rata = total / n;` dengan dua integer: pecahannya sudah hilang (*fix*: `(double)total / n`) |
| CS053 | `empty-statement-body` | `;` nyasar setelah `for (...)`, `while (...)`, atau `if (...)` (*fix* kalau diikuti blok) |
| CS054 | `switch-fallthrough` | `case` tanpa `break` yang lanjut ke `case` berikutnya |
| CS055 | `use-after-free` | Memakai pointer setelah `free(p)`, atau `free` dua kali |
| CS056 | `void-main` | `void main()`; standar C mewajibkan `int main` (*fix*) |
| CS057 | `fflush-stdin` | `fflush(stdin)`, yang tidak terdefinisi di standar C |

Kebalikannya ditandai ✓ sebagai praktik baik: GP006 (`malloc`/`fopen` yang di-`free`/`fclose`), GP007 (penghitung yang diberi nilai awal sebelum loop), dan GP008 (`p = NULL;` tepat setelah `free(p)`).

### Sinyal gaya AI (AIS001–AIS015)

| Sinyal | Yang terlihat |
| --- | --- |
| AIS001 | Banyak komentar yang hanya mengulang baris di bawahnya |
| AIS002 | Docstring atau JSDoc yang hanya mengulang nama dan tipe parameter |
| AIS003 | Class atau struct bernama …Manager, …Service, …Handler, …Engine dengan satu atau dua method |
| AIS004 | Emoji di string output (✅, ❌, 🚀) |
| AIS005 | Komentar "Step 1:", "Step 2:" yang menarasikan kode |
| AIS006 | Data contoh seperti "John Doe", "example.com", "123 Main St" |
| AIS007 | `await` per elemen di dalam loop `for` untuk request yang sebenarnya bisa jalan bersamaan (JS/TS); loop `while`, `for await`, dan jeda seperti `sleep` tidak dihitung |
| AIS008 | Banyak anotasi `any` ditambah cast `as any` (TS) |
| AIS009 | `realloc` yang menambah buffer satu elemen per putaran (C) |
| AIS010 | Struct hasil yang punya flag sukses sekaligus kode error (C/C++) |
| AIS011 | `isinstance` untuk nilai yang tipenya sudah dianotasi (Python) |
| AIS012 | Nama megah: Enterprise, Universal, Ultimate, Advanced, Robust |
| AIS013 | `except Exception` yang hanya mencetak error lalu diam (Python), atau `catch` yang hanya `console.error` lalu `return null` / `[]` (JS/TS) |
| AIS014 | Komentar bergaya tutorial untuk pembaca: "feel free to", "adjust as needed", "customize this to fit your needs" (minimal dua) |
| AIS015 | Blok "Example usage" yang tertinggal di modul yang bukan contoh atau tes |

Jumlah sinyal berbeda menentukan levelnya: tidak ada (atau file di bawah 8 baris kode) berarti `insufficient_evidence`, satu berarti `few_signals`, dua atau tiga `some_signals`, empat ke atas `many_signals`. Pengembang mengukurnya pada 2.927 file nyata dari proyek seperti CPython, Django, Redis, dan VS Code: 92,9% `insufficient_evidence`, 6,6% `few_signals`, 0,5% `some_signals`, dan tidak ada yang `many_signals`. Pada kalibrasi kedua (19.214 file dari Django, Flask, VS Code, Next.js, Redis, curl, dan lainnya), file yang memunculkan sinyal apa pun justru turun dari 12,5% ke 10,5% walaupun ada sinyal baru, karena AIS007 dipersempit. Sinyal ini tidak pernah memotong skor dan bukan penentuan penulis.

### Versi bersih

Keluaran yang sama intinya (tanpa riwayat dan log) bisa ditulis dalam 12 baris. Code Slop memberinya skor 98,9 tanpa temuan:

```c
#include <stdio.h>

int main(void) {
    const double pairs[4][2] = {{10, 20}, {30, 40}, {50, 60}, {70, 80}};

    for (int i = 0; i < 4; i++) {
        double a = pairs[i][0];
        double b = pairs[i][1];
        printf("Batch %d: %.2f + %.2f = %.2f\n", i + 1, a, b, a + b);
        printf("Batch %d: %.2f - %.2f = %.2f\n", i + 1, a, b, a - b);
        printf("Batch %d: %.2f * %.2f = %.2f\n", i + 1, a, b, a * b);
    }
    return 0;
}
```

### Cara belajar dari pola ini

1. Ambil kode dari chatbot atau dari tugasmu, lalu jalankan `pbpaste | codeslop analyze - -l c --explain`.
2. Baca setiap ▶ dan baris `fix:`-nya, lalu perbaiki satu per satu.
3. Jalankan lagi dan bandingkan skornya.
4. Tanya dirimu: apakah setiap fungsi, variabel, dan komentar punya alasan untuk ada? Kalau tidak, hapus.

## 6. FAQ dan troubleshooting

| Pesan atau gejala | Penyebab | Solusi |
| --- | --- | --- |
| `zsh: command not found: codeslop` | Alias belum dibuat, atau Terminal belum memuat ulang `~/.zshrc` | Ulangi langkah 6 di bagian 2, lalu `source ~/.zshrc` atau buka Terminal baru. Cek dengan `grep codeslop ~/.zshrc`. |
| `zsh: command not found: uv` | uv belum terpasang, atau Terminal belum dibuka ulang setelah memasang | Jalankan lagi perintah pemasangan uv, lalu tutup dan buka Terminal. |
| `zsh: command not found: git` atau muncul jendela "Install Command Line Developer Tools" | git belum terpasang | Klik **Install** di jendela itu, tunggu selesai, lalu ulangi perintahnya. |
| `error: Failed to spawn: codeslop` | `uv run codeslop` dijalankan di luar folder `~/code-slop` tanpa alias | Pakai alias `codeslop` (yang sudah berisi `--project ~/code-slop`), atau `cd ~/code-slop` dulu. |
| `fatal: destination path 'code-slop' already exists` | Repo sudah pernah di-clone | Tidak perlu clone lagi. Untuk memperbarui: `cd ~/code-slop && git pull`. |
| `error: tugas.c: no such file or directory` | Kamu berada di folder yang salah, atau nama file salah ketik | Cek posisimu dengan `pwd` dan isinya dengan `ls`, atau seret file dari Finder ke Terminal untuk menulis path lengkap. |
| `Syntax error at line 1, column 1: unexpected 'pbpaste \| codeslop ...'` | Yang ter-copy adalah perintahnya, bukan kodemu | Copy kodenya dulu, **lalu** ketik perintahnya (atau tekan panah atas untuk memanggil perintah sebelumnya). |
| Syntax error padahal kode C/JS-mu benar | Lupa `--language`, sehingga kode dari clipboard dibaca sebagai Python | Tambahkan `-l c`, `-l cpp`, `-l javascript`, atau `-l typescript`. |
| `language 'unknown' is not supported yet` | Ekstensi file tidak didukung (misalnya `.md` atau `.java`) | Code Slop hanya membaca Python, JS/TS, C, dan C++. |
| `Invalid value for '--language'` | Nama bahasa salah | Pilihan yang sah: `python`, `javascript`, `typescript`, `c`, `cpp`. |
| Warna aneh atau simbol rusak | Terminal tidak mendukung warna | Jalankan dengan `NO_COLOR=1 codeslop analyze ...`. |

### Pertanyaan umum

**Apakah kodeku dikirim ke internet?** Tidak. CLI berjalan sepenuhnya di laptopmu, tanpa API key. Kode hanya dikirim ke penyedia AI kalau kamu memakai fitur AI di web app dan menyetujuinya.

**Apakah Code Slop menjalankan kodeku?** Tidak. `analyze` hanya membaca kode. Satu-satunya yang menjalankan kode adalah `codeslop bench`, dan itu pun di proses terpisah yang dibatasi.

**Apakah skor rendah berarti kodenya buatan AI?** Tidak. Skor mengukur kualitas, bukan penulis. Banyak kode manusia yang slop, dan banyak kode AI yang bersih. Tabel "AI-style signals" pun hanya sinyal gaya, bukan bukti siapa penulisnya.

**Skor berapa yang "bagus"?** Tidak ada batas resmi. Sebagai patokan, median kode asli yang diuji pengembang sekitar 91–94. Lebih penting dari angkanya: baca setiap temuan dan putuskan apakah layak diperbaiki.

**Kenapa ada fungsi yang Big-O-nya `unknown`?** Karena Code Slop tidak mau menebak. Loop `while`, rekursi, dan pemanggilan fungsi dari file lain tidak bisa dihitung dengan pasti dari teks kode saja.

**Bagaimana memperbarui Code Slop?** `cd ~/code-slop && git pull`. Paket baru otomatis dipasang saat kamu menjalankan `codeslop` berikutnya.

**Bagaimana menghapus Code Slop?** Hapus folder `~/code-slop` dan baris `alias codeslop=...` di `~/.zshrc`.

## Sumber

- Repo Code Slop: [README.md](../README.md), [apps/cli/README.md](../apps/cli/README.md), [architecture.md](architecture.md), [scoring.md](scoring.md), [rules.md](rules.md), [strengths.md](strengths.md), [ai-style.md](ai-style.md), [korpus slop](../tests/fixtures/slop-corpus/README.md)
- [Dokumentasi pemasangan uv](https://docs.astral.sh/uv/getting-started/installation/)
- [DevClass: laporan GitClear 2025 tentang kualitas kode dan AI](https://www.devclass.com/ai-ml/2025/02/20/ai-is-eroding-code-quality-states-new-in-depth-report/1626250)
- [Zhu, Tsantalis, Rigby: AI-Generated Smells (arXiv 2605.02741)](https://arxiv.org/html/2605.02741v1)
- [Sabra, Schmitt, Tyler: Assessing the Quality and Security of AI-Generated Code (arXiv 2508.14727)](https://arxiv.org/abs/2508.14727)
- [Suh dkk.: An Empirical Study on Automatically Detecting AI-Generated Source Code (arXiv 2411.04299)](https://arxiv.org/html/2411.04299v1)
