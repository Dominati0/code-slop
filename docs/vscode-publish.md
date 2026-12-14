# Menerbitkan ekstensi VS Code

Panduan ini untuk pemilik repositori. Setelah langkah A dan B selesai (sekali saja), menerbitkan versi baru
cukup dengan menekan satu tombol di GitHub (langkah C).

Ekstensi diterbitkan di dua tempat:

* **VS Code Marketplace**, tempat VS Code biasa mencari ekstensi.
* **Open VSX**, tempat VSCodium, Cursor dan editor lain yang mirip VS Code mencari ekstensi.

Kedua toko memakai nama penerbit **`dominati0`** (ada di `apps/vscode/package.json`, kolom `publisher`). Nama
ini harus sama persis di semua langkah. Nama ekstensinya menjadi `dominati0.codeslop`.

Jangan pernah menempelkan token atau kata sandi di chat atau di file repositori. Token hanya disimpan sebagai
*secret* di pengaturan GitHub.

## A. VS Code Marketplace

Marketplace tidak memakai token. GitHub membuktikan sendiri bahwa yang menerbitkan adalah workflow di repositori
ini (namanya *Trusted Publishing*).

1. Buka <https://marketplace.visualstudio.com/manage> dan masuk dengan akun Microsoft. Kalau belum punya, pilih
   *Create one*; alamat Gmail juga bisa dipakai.
2. Pilih **Create publisher**, lalu isi:
   * **ID**: `dominati0` (tidak bisa diubah nanti).
   * **Name**: nama yang tampil di toko, misalnya `Code Slop`.

   Kolom lain boleh dikosongkan. Tekan **Create**. Kalau ID `dominati0` sudah dipakai orang lain, pilih ID lain
   dan ganti kolom `publisher` di `apps/vscode/package.json` dengan ID itu.
3. Di halaman publisher, buka tab **Trusted Publishing**, buka **Create**, lalu isi persis seperti ini:
   * **Policy name**: `github-publish`
   * **Repository owner**: `Dominati0`
   * **Repository**: `code-slop`
   * **Workflow**: `vscode-publish.yml`
   * **Environment**: kosongkan

   Tekan **Create**.

## B. Open VSX

1. Buat akun Eclipse di <https://accounts.eclipse.org/user/register>. Di kolom **GitHub Username**, isi
   `Dominati0`.
2. Buka <https://open-vsx.org>, tekan **Log in**, dan masuk dengan GitHub.
3. Tekan foto profil di kanan atas, pilih **Settings**, lalu **Log in with Eclipse** dan masuk dengan akun
   Eclipse tadi. Tekan **Show Publisher Agreement**, baca, lalu **Agree**.
4. Masih di Settings, buka **Access Tokens**, tekan **Generate New Token**, beri keterangan `github-actions`,
   lalu salin tokennya. Token hanya ditampilkan sekali.
5. Buka <https://github.com/Dominati0/code-slop/settings/secrets/actions>, tekan **New repository secret**, lalu
   isi:
   * **Name**: `OVSX_PAT`
   * **Secret**: tempel token dari langkah 4

   Tekan **Add secret**. Token sekarang tersimpan aman dan tidak terlihat lagi oleh siapa pun.

## C. Menerbitkan

Ekstensi membutuhkan alat `codeslop` versi 0.3.0 atau lebih baru, jadi terbitkan setelah rilis v0.3.0 ada di
<https://github.com/Dominati0/code-slop/releases>.

1. Buka <https://github.com/Dominati0/code-slop/actions/workflows/vscode-publish.yml>.
2. Tekan **Run workflow**, biarkan kedua kotak tercentang, lalu tekan **Run workflow** yang hijau.
3. Tunggu sampai tanda centang hijau muncul (sekitar dua menit). Setelah beberapa menit pemeriksaan oleh toko,
   ekstensi muncul di:
   * <https://marketplace.visualstudio.com/items?itemName=dominati0.codeslop>
   * <https://open-vsx.org/extension/dominati0/codeslop>

Kalau ada langkah yang merah, buka langkah itu, salin pesan kesalahannya (pesan ini tidak berisi token), dan
kirimkan ke Claude.

**Rencana cadangan untuk Marketplace.** Kalau langkah *Publish to the VS Code Marketplace* gagal, buka hasil
workflow, unduh **codeslop-vsix** di bagian *Artifacts*, ekstrak, lalu di
<https://marketplace.visualstudio.com/manage> pilih **New extension** → **Visual Studio Code** dan unggah file
`codeslop.vsix`.

## Versi berikutnya

1. Naikkan `version` di `apps/vscode/package.json` (misalnya `0.3.0` menjadi `0.3.1`) dan tulis perubahannya di
   `apps/vscode/CHANGELOG.md`.
2. Setelah perubahan itu masuk ke `main`, jalankan workflow lagi seperti di langkah C, atau buat tag
   `vscode-v0.3.1`.

Versi yang sudah pernah terbit dilewati, jadi menjalankan workflow dua kali tidak merusak apa pun.

**Opsional, setelah terbit pertama di Open VSX:** di <https://open-vsx.org/user-settings/trusted-publishers>,
tambahkan GitHub Actions untuk ekstensi `codeslop` dengan pemilik `Dominati0`, repositori `code-slop` dan workflow
`vscode-publish.yml`. Setelah itu secret `OVSX_PAT` boleh dihapus; workflow otomatis memakai Trusted Publishing
kalau secret itu tidak ada.
