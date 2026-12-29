import asyncio
import subprocess
import tempfile
import time
from pathlib import Path

import psutil
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from engine import Engine

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
engine = Engine()
gate = asyncio.Lock()
limit = 32 * 1024**2


@app.get("/health")
def health():
    return {"ready": True, "language": "fa", "bytes": Path("fa.tzf").stat().st_size}


def run(data):
    start = time.perf_counter()
    with tempfile.NamedTemporaryFile() as audio:
        audio.write(data)
        audio.flush()
        try:
            pcm = subprocess.run([
                "ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file",
                "-format_whitelist", "wav,mp3,mov,matroska,webm,ogg,flac,aac",
                "-i", audio.name, "-map", "0:a:0", "-t", "601", "-ac", "1",
                "-ar", "16000", "-f", "f32le", "pipe:1"
            ], capture_output=True, timeout=45, check=True).stdout
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            raise HTTPException(422, "decode")
    duration = len(pcm)/64000
    if duration > 600:
        raise HTTPException(413, "duration")
    if not duration:
        raise HTTPException(422, "empty")
    samples = memoryview(pcm).cast("f")
    step = max(1, len(samples)//160)
    peaks = [round(max(map(abs, samples[i:i+step])), 3)
             for i in range(0, len(samples), step)]
    cpu, wall = time.process_time(), time.perf_counter()
    text = engine.decode(pcm)
    elapsed = max(time.perf_counter()-wall, 1e-6)
    usage = 100*(time.process_time()-cpu)/elapsed
    return dict(text=text, peaks=peaks, seconds=duration, inference=elapsed,
                total=time.perf_counter()-start, rtf=elapsed/duration,
                cpu=round(usage, 1), rss_mib=round(psutil.Process().memory_info().rss/2**20, 1))


@app.post("/transcribe")
async def transcribe(request: Request):
    if request.headers.get("x-lab") != "1":
        raise HTTPException(403)
    if gate.locked():
        raise HTTPException(429)
    async with gate:
        data = bytearray()
        async for chunk in request.stream():
            if len(data)+len(chunk) > limit:
                raise HTTPException(413, "size")
            data.extend(chunk)
        return await asyncio.to_thread(run, data)


app.mount("/", StaticFiles(directory="web", html=True))
