# Project IoT – JARVIS

Asisten AI pribadi yang bisa diajak ngobrol, dibangun bertahap:

1. **Otak**: chat teks dengan memori percakapan ✅
2. **Telinga**: suara → teks (Whisper / Vosk)
3. **Mulut**: teks → suara (Piper / TTS online)
4. **Tangan**: kontrol perangkat IoT dan kamera dengan deteksi objek

## Cara menjalankan (CLI)

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env             # Windows: copy .env.example .env
# edit .env, isi JARVIS_API_KEY

python jarvis.py --models        # cek key & lihat model yang tersedia
python jarvis.py                 # mulai ngobrol
```

Perintah saat chat: `/reset`, `/model <nama>`, `/keluar`.

## Versi web

Antarmuka ngobrol di browser (fastapi + satu halaman HTML, jawaban mengalir
token demi token). Riwayat percakapan disimpan per sesi di memori server.

Tombol **Suara** di header membacakan setiap jawaban (text-to-speech bahasa
Indonesia lewat Google Translate TTS, tanpa kunci API; dipotong per kalimat
≤170 karakter lalu disambung, maksimal 1.200 karakter pertama). Pilihan suara
disimpan di `localStorage`.

```bash
pip install -r requirements.txt
python -m uvicorn server:app --host 127.0.0.1 --port 8090
# buka http://127.0.0.1:8090
```

Di VPS layanan ini berjalan sebagai `jarvis-web.service` di belakang nginx
(`https://jarvis.149.118.48.158.nip.io`, login dasar `jarvis`; sandi di
`/root/.jarvis-akses`).

### Pilihan "otak" AI

| Provider | `JARVIS_BASE_URL` | Catatan |
|---|---|---|
| OpenCode Go | `https://opencode.ai/zen/go/v1` | Wajib header `x-opencode-session`; sudah dikirim otomatis oleh `jarvis.py` dan `server.py` |
| Ollama (offline) | `http://localhost:11434/v1` | Gratis, perlu `ollama pull qwen2.5:7b` dulu |

`JARVIS_MODEL` diisi nama model persis seperti di daftar `--models`
(contoh: `deepseek-v4.1-flash` = DeepSeek V4.1 Flash 1214).

> File `.env` berisi API key dan **tidak boleh** di-commit (sudah ada di `.gitignore`).
