FROM rust:1.92-bookworm AS build
WORKDIR /src
ARG REV=c2e03f26442ab2e4b9e14c3919a85eede2f86d84
RUN git init . && git remote add origin https://github.com/dkaraush/tinyasr.git && git fetch --depth=1 --filter=blob:none origin "$REV" && git checkout "$REV" -- Cargo.toml src LICENSE && git ls-tree -r --name-only "$REV" models | grep -E '^models/(fa\.tzf|silero_vad\.onnx)(\.gz)?$' | xargs git checkout "$REV" --
RUN sed -i 's/"staticlib"/"cdylib"/' Cargo.toml && cargo build --release --features c-api --offline
RUN mkdir /assets && for f in fa.tzf silero_vad.onnx; do if test -f models/$f.gz; then gzip -dc models/$f.gz > /assets/$f || exit 1; else cp models/$f /assets/ || exit 1; fi; done && cp LICENSE /assets/TinyASR-LICENSE

FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir fastapi==0.121.2 uvicorn==0.38.0 psutil==7.1.3
WORKDIR /lab
COPY --from=build /assets/ ./
COPY --from=build /src/target/release/libtinyasr.so ./
COPY backend/ ./
COPY frontend/ ./web/
USER 10001
RUN python -B -c "from app import engine; assert engine.decode(bytes(64000)) == ''"
CMD ["python","-B","-m","uvicorn","app:app","--host","0.0.0.0","--port","8000","--no-access-log"]
