# Project IoT – JARVIS

Asisten AI pribadi yang bisa diajak ngobrol, dibangun bertahap:

1. **Otak**: chat teks dengan memori percakapan ✅ *(tahap ini)*
2. **Telinga**: suara → teks (Whisper / Vosk)
3. **Mulut**: teks → suara (Piper / TTS online)
4. **Tangan**: kontrol perangkat IoT dan kamera dengan deteksi objek

## Cara menjalankan

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env             # Windows: copy .env.example .env
# edit .env, isi JARVIS_API_KEY

python jarvis.py --models        # cek key & lihat model yang tersedia
python jarvis.py                 # mulai ngobrol
```

### Pilihan "otak" AI

| Provider | `JARVIS_BASE_URL` | Catatan |
|---|---|---|
| OpenCode Go | `https://opencode.ai/zen/go/v1` | Jika error 404, coba `https://opencode.ai/inference/openai/v1` |
| Ollama (offline) | `http://localhost:11434/v1` | Gratis, perlu `ollama pull qwen2.5:7b` dulu |

Perintah saat chat: `/reset`, `/model <nama>`, `/keluar`.

> File `.env` berisi API key dan **tidak boleh** di-commit (sudah ada di `.gitignore`).
