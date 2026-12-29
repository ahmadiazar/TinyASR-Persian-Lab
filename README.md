# TinyASR Persian Lab

[راهنمای فارسی](README.fa.md) · CPU transcription for Persian recordings with a bilingual, self-hosted web UI.

## Offline Windows package

Open [Offline Windows package](https://github.com/ahmadiazar/TinyASR-Persian-Lab/actions/workflows/offline.yml), choose the latest successful run and download **TinyASR-Windows-Offline** under Artifacts while signed in. Extract the ZIP, start Docker Desktop in Linux container mode and run **start-offline.cmd**. The image includes the Persian model. Artifacts expire after 14 days. If unavailable, use the source build below. Abar Mid is used when installed locally. The app has no transcription fee or external API requirement.

## Start

With Docker Desktop running in Linux container mode, open a terminal in this directory and run

    docker compose up --build --wait

Open [localhost:8765](http://localhost:8765). Record or pick audio, then transcribe, edit, copy or save UTF-8 text. The language toggle affects only the UI. Stop with `docker compose down`. After building, `docker compose up --no-build --pull never` uses the local image. The first build needs GitHub, Debian, PyPI and Docker Hub connectivity.

## How it works

FFmpeg decodes WAV, MP3, OGG, WebM, M4A or FLAC to mono 16 kHz float PCM. A FastAPI process calls the [TinyASR](https://github.com/dkaraush/tinyasr/tree/c2e03f26442ab2e4b9e14c3919a85eede2f86d84) Rust C ABI in file mode with Persian, beam 4 and four threads. The build changes the Rust library target to cdylib and loads fa.tzf and Silero VAD. No GPU or API key is required.

Single-user tool for trusted recordings up to 256 MiB without a fixed duration limit. Keep it on loopback. The API has no authentication. Audio travels to the local container and uses a temporary file on tmpfs. No recording history. Browser playback and waveform preview depend on codec support.

    curl -H "X-Lab: 1" --data-binary @samples/formal.wav http://127.0.0.1:8765/transcribe

## Measure locally

Save a verbatim reference as samples/formal.txt. Run with Python 3.10+ from the project root.

    python benchmarks/run.py samples/formal.wav samples/casual.wav

One warm-up followed by three runs. Time and resource figures are medians. WER and CER use the first measured transcript. Normalization unifies Arabic kaf/yeh and digits, removes marks, and treats punctuation and ZWNJ as word boundaries. CER excludes spaces. RTF = inference seconds / audio seconds. Total includes decoding and waveform computation, excluding upload. CPU is process CPU time divided by inference wall time, so 100% represents one core. RSS is sampled after inference, not peak RAM. See [sample design](samples/README.md). No local performance results are claimed.

## Credits

Independent project by Mohammad Ahmadiazar. MIT for this wrapper. Upstream [TinyASR](https://github.com/dkaraush/tinyasr) and [model card](https://huggingface.co/TelegramMessenger/TinyASR), [Silero VAD](https://github.com/snakers4/silero-vad), [FFmpeg](https://ffmpeg.org/) and other dependencies retain their own licenses. Source repository contains no model weights.
