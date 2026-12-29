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
limit = 256 * 1024**2


@app.get("/health")
def health():
    return {"ready": True, "language": "fa", "bytes": Path("fa.tzf").stat().st_size}


def run(path):
    start = time.perf_counter()
    cmd = [
        "ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file",
        "-format_whitelist", "wav,mp3,mov,matroska,webm,ogg,flac,aac",
        "-i", path, "-map", "0:a:0", "-ac", "1", "-ar", "16000", "-f", "f32le", "pipe:1"
    ]
    count = 0
    bins = []
    prep_time = prep_cpu = 0.0

    def chunks(pipe):
        nonlocal count, prep_time, prep_cpu
        while True:
            mark, cpu_mark = time.perf_counter(), time.process_time()
            block = pipe.read(64000)
            if block:
                if len(block) % 4:
                    raise HTTPException(422, "decode")
                count += len(block)
                samples = memoryview(block).cast("f")
                for i in range(0, len(samples), 1600):
                    bins.append(round(max(map(abs, samples[i:i+1600:4])), 3))
            prep_time += time.perf_counter() - mark
            prep_cpu += time.process_time() - cpu_mark
            if not block:
                return
            yield block

    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        try:
            cpu, wall = time.process_time(), time.perf_counter()
            text = engine.decode_chunks(chunks(proc.stdout))
            elapsed = max(time.perf_counter()-wall-prep_time, 1e-6)
            usage = max(0, 100*(time.process_time()-cpu-prep_cpu)/elapsed)
            if proc.wait() or not count:
                raise HTTPException(422, "decode")
        finally:
            if proc.poll() is None:
                proc.kill()
    duration = count/64000
    step = (len(bins)+159)//160
    peaks = [max(bins[i:i+step]) for i in range(0, len(bins), step)]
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
        with tempfile.NamedTemporaryFile() as audio:
            async for chunk in request.stream():
                if audio.tell()+len(chunk) > limit:
                    raise HTTPException(413, "size")
                audio.write(chunk)
            audio.flush()
            return await asyncio.to_thread(run, audio.name)


app.mount("/", StaticFiles(directory="web", html=True))
