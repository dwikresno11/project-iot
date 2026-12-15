#!/usr/bin/env python3
"""Jarvis - asisten AI pribadi yang bisa diajak ngobrol (tahap 1: otak / chat teks).

Bekerja dengan API apa pun yang kompatibel dengan OpenAI Chat Completions:
OpenCode Go, Ollama (lokal/offline), dan lainnya. Atur lewat file .env.

Pemakaian:
    python jarvis.py            # mulai ngobrol
    python jarvis.py --models   # lihat daftar model yang tersedia
"""

import argparse
import os
import sys
import uuid
from datetime import datetime

from dotenv import load_dotenv
from openai import APIError, OpenAI

load_dotenv()

BASE_URL = os.getenv("JARVIS_BASE_URL", "https://opencode.ai/zen/go/v1")
API_KEY = os.getenv("JARVIS_API_KEY", "")
USER_NAME = os.getenv("JARVIS_USER_NAME", "Bos")
MAX_HISTORY = 40  # jumlah pesan terakhir yang diingat

HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]


def system_prompt() -> str:
    now = datetime.now()
    waktu = f"{HARI[now.weekday()]}, {now:%d-%m-%Y %H:%M}"
    return (
        "Kamu adalah JARVIS, asisten AI pribadi yang cerdas, sopan, sedikit jenaka, "
        f"dan setia. Kamu memanggil penggunamu '{USER_NAME}'. "
        "Jawab dalam bahasa Indonesia yang santai tapi rapi, kecuali diminta bahasa lain. "
        "Jawaban singkat dan langsung ke inti, karena nanti jawabanmu akan diucapkan lewat suara. "
        "Jika tidak tahu, katakan terus terang. "
        f"Waktu saat ini: {waktu}."
    )


def make_client() -> OpenAI:
    if not API_KEY:
        sys.exit("JARVIS_API_KEY belum diisi. Salin .env.example menjadi .env lalu isi key-nya.")
    # OpenCode Go mewajibkan header ini agar permintaan bisa dirutekan.
    return OpenAI(
        api_key=API_KEY,
        base_url=BASE_URL,
        default_headers={"x-opencode-session": str(uuid.uuid4())},
    )


def list_models(client: OpenAI) -> list[str]:
    return sorted(m.id for m in client.models.list().data)


def pick_model(client: OpenAI) -> str:
    model = os.getenv("JARVIS_MODEL", "").strip()
    if model:
        return model
    try:
        models = list_models(client)
    except APIError as e:
        sys.exit(f"Gagal mengambil daftar model ({e}). Isi JARVIS_MODEL di .env secara manual.")
    if not models:
        sys.exit("Server tidak mengembalikan model apa pun. Isi JARVIS_MODEL di .env.")
    return models[0]


def chat_loop(client: OpenAI, model: str) -> None:
    history: list[dict] = []
    print(f"JARVIS online (model: {model}).")
    print("Perintah: /reset = lupakan percakapan, /model <nama> = ganti model, /keluar = selesai\n")

    while True:
        try:
            user = input(f"{USER_NAME} > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nJARVIS > Sampai jumpa, " + USER_NAME + ".")
            return
        if not user:
            continue
        if user in ("/keluar", "/exit", "/quit"):
            print("JARVIS > Sampai jumpa, " + USER_NAME + ".")
            return
        if user == "/reset":
            history.clear()
            print("JARVIS > Ingatan percakapan sudah dihapus.\n")
            continue
        if user.startswith("/model"):
            parts = user.split(maxsplit=1)
            if len(parts) == 2:
                model = parts[1]
            print(f"JARVIS > Model aktif: {model}\n")
            continue

        history.append({"role": "user", "content": user})
        history = history[-MAX_HISTORY:]
        messages = [{"role": "system", "content": system_prompt()}] + history

        print("JARVIS > ", end="", flush=True)
        reply = ""
        try:
            stream = client.chat.completions.create(model=model, messages=messages, stream=True)
            for chunk in stream:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta.content or ""
                reply += delta
                print(delta, end="", flush=True)
        except APIError as e:
            print(f"[error dari API: {e}]")
            history.pop()  # jangan simpan pesan yang gagal dijawab
            print()
            continue
        except KeyboardInterrupt:
            print(" [dihentikan]")
        print("\n")
        history.append({"role": "assistant", "content": reply})


def main() -> None:
    parser = argparse.ArgumentParser(description="JARVIS - asisten AI pribadi")
    parser.add_argument("--models", action="store_true", help="tampilkan daftar model lalu keluar")
    args = parser.parse_args()

    client = make_client()
    if args.models:
        for m in list_models(client):
            print(m)
        return
    chat_loop(client, pick_model(client))


if __name__ == "__main__":
    main()
