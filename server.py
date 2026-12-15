#!/usr/bin/env python3
"""Jarvis versi web - antarmuka ngobrol di browser untuk asisten AI pribadi.

Backend FastAPI tipis di atas API yang kompatibel dengan OpenAI Chat Completions
(OpenCode Go, Ollama, dan lainnya). Konfigurasi tetap lewat file .env.

Jalankan lokal:
    .venv/bin/python -m uvicorn server:app --host 127.0.0.1 --port 8090
"""

import hashlib
import json
import os
import re
import uuid
from datetime import datetime
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from openai import APIError, OpenAI

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

BASE_URL = os.getenv("JARVIS_BASE_URL", "https://opencode.ai/zen/go/v1")
API_KEY = os.getenv("JARVIS_API_KEY", "")
USER_NAME = os.getenv("JARVIS_USER_NAME", "Bos")
MODEL = os.getenv("JARVIS_MODEL", "").strip() or "deepseek-v4.1-flash"
MAX_HISTORY = 40  # jumlah pesan terakhir yang diingat per sesi
MAX_SESSIONS = 200  # batas sesi di memori agar tidak bocor

HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]

# Riwayat percakapan per sesi (cookie). Cukup untuk pemakaian pribadi;
# hilang saat layanan di-restart.
SESSIONS: dict[str, list[dict]] = {}

app = FastAPI(title="Jarvis Web", docs_url=None, redoc_url=None, openapi_url=None)

_client: OpenAI | None = None


def client() -> OpenAI:
    global _client
    if not API_KEY:
        raise RuntimeError("JARVIS_API_KEY belum diisi di .env")
    if _client is None:
        # OpenCode Go mewajibkan header ini agar permintaan bisa dirutekan.
        _client = OpenAI(
            api_key=API_KEY,
            base_url=BASE_URL,
            timeout=120.0,
            default_headers={"x-opencode-session": str(uuid.uuid4())},
        )
    return _client


def system_prompt() -> str:
    now = datetime.now()
    waktu = f"{HARI[now.weekday()]}, {now:%d-%m-%Y %H:%M}"
    return (
        "Kamu adalah JARVIS, asisten AI pribadi yang cerdas, sopan, sedikit jenaka, "
        f"dan setia. Kamu memanggil penggunamu '{USER_NAME}'. "
        "Jawab dalam bahasa Indonesia yang santai tapi rapi, kecuali diminta bahasa lain. "
        "Jawaban singkat dan langsung ke inti; gunakan daftar poin bila memang membantu, "
        "dan blok kode bila diminta menulis kode. "
        "Jika tidak tahu, katakan terus terang. "
        f"Waktu saat ini: {waktu}."
    )


def get_session(request: Request, response: JSONResponse | None = None) -> tuple[str, list[dict]]:
    sid = request.cookies.get("jarvis_sid")
    if not sid or sid not in SESSIONS:
        sid = uuid.uuid4().hex
        if len(SESSIONS) >= MAX_SESSIONS:
            # Buang sesi tertua (urutan sisip dict di Python 3.7+).
            SESSIONS.pop(next(iter(SESSIONS)))
        SESSIONS[sid] = []
        if response is not None:
            response.set_cookie(
                "jarvis_sid",
                sid,
                httponly=True,
                samesite="lax",
                max_age=60 * 60 * 24 * 30,
            )
    return sid, SESSIONS[sid]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(BASE_DIR / "web" / "index.html")


@app.get("/api/info")
def info(request: Request) -> JSONResponse:
    resp = JSONResponse({"model": MODEL, "user_name": USER_NAME})
    get_session(request, resp)
    return resp


@app.post("/api/reset")
def reset(request: Request) -> JSONResponse:
    resp = JSONResponse({"ok": True})
    sid, history = get_session(request, resp)
    history.clear()
    return resp


# --- Suara (text-to-speech) ------------------------------------------------
# Google Translate TTS: MP3 24 kHz mono, tidak perlu kunci API. Dipotong per
# kalimat <=170 karakter lalu digabung (MP3 hasil encoder sama bisa disambung).
TTS_URL = "https://translate.google.com/translate_tts"
TTS_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124 Safari/537.36"
)
TTS_MAX_CHARS = 1200
TTS_CACHE: dict[str, bytes] = {}
TTS_CACHE_MAX = 64


def bersihkan_untuk_suara(text: str) -> str:
    text = re.sub(r"```[\s\S]*?```", " Kode. ", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"[*_#>]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def pecah_teks(text: str, batas: int = 170) -> list[str]:
    kalimat = [k.strip() for k in re.split(r"(?<=[.!?;:])\s+|\n+", text) if k.strip()]
    potong: list[str] = []
    for k in kalimat:
        while len(k) > batas:
            spasi = k.rfind(" ", 0, batas)
            if spasi <= 0:
                spasi = batas
            potong.append(k[:spasi].strip())
            k = k[spasi:].strip()
        if k:
            potong.append(k)
    hasil: list[str] = []
    kini = ""
    for k in potong:
        if kini and len(kini) + 1 + len(k) > batas:
            hasil.append(kini)
            kini = k
        else:
            kini = (kini + " " + k).strip()
    if kini:
        hasil.append(kini)
    return hasil


async def ambil_suara(teks: str) -> bytes:
    kunci = hashlib.sha256(teks.encode()).hexdigest()
    if kunci in TTS_CACHE:
        return TTS_CACHE[kunci]
    potongan = pecah_teks(teks)
    if not potongan:
        raise ValueError("teks kosong")
    hasil = bytearray()
    async with httpx.AsyncClient(timeout=30.0, headers={"User-Agent": TTS_UA}) as klien:
        for bagian in potongan:
            r = await klien.get(
                TTS_URL,
                params={
                    "ie": "UTF-8",
                    "q": bagian,
                    "tl": "id",
                    "client": "tw-ob",
                    "ttsspeed": "1",
                },
            )
            r.raise_for_status()
            if len(r.content) < 1000:
                raise ValueError("balasan TTS terlalu pendek")
            hasil += r.content
    data = bytes(hasil)
    if len(TTS_CACHE) >= TTS_CACHE_MAX:
        TTS_CACHE.pop(next(iter(TTS_CACHE)))
    TTS_CACHE[kunci] = data
    return data


@app.post("/api/tts")
async def tts(request: Request):
    try:
        payload = await request.json()
    except Exception:
        return JSONResponse({"error": "body harus JSON"}, status_code=400)
    teks = bersihkan_untuk_suara(str(payload.get("text") or ""))
    if not teks:
        return JSONResponse({"error": "teks kosong"}, status_code=400)
    teks = teks[:TTS_MAX_CHARS]
    try:
        data = await ambil_suara(teks)
    except Exception as e:
        return JSONResponse({"error": f"gagal membuat suara: {e}"}, status_code=502)
    return Response(content=data, media_type="audio/mpeg", headers={"Cache-Control": "private, max-age=3600"})


@app.post("/api/chat")
async def chat(request: Request) -> StreamingResponse:
    try:
        payload = await request.json()
    except Exception:
        return JSONResponse({"error": "body harus JSON"}, status_code=400)

    message = (payload.get("message") or "").strip()
    if not message:
        return JSONResponse({"error": "pesan kosong"}, status_code=400)
    if len(message) > 8000:
        return JSONResponse({"error": "pesan terlalu panjang (maks 8000 karakter)"}, status_code=400)

    sid, history = get_session(request)
    history.append({"role": "user", "content": message})
    del history[:-MAX_HISTORY]
    messages = [{"role": "system", "content": system_prompt()}] + history

    def sse(event: dict) -> str:
        return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

    async def stream():
        reply = ""
        try:
            completion = client().chat.completions.create(
                model=MODEL,
                messages=messages,
                stream=True,
            )
            for chunk in completion:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta.content or ""
                if delta:
                    reply += delta
                    yield sse({"delta": delta})
        except APIError as e:
            history.pop()  # jangan simpan pesan yang gagal dijawab
            yield sse({"error": f"error dari API: {e}"})
            return
        except Exception as e:  # jaringan putus, dsb.
            history.pop()
            yield sse({"error": f"error: {e}"})
            return
        history.append({"role": "assistant", "content": reply})
        yield sse({"done": True})

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
