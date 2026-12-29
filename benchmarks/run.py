"""Run against localhost with Python 3.10+. No third-party packages."""
import json
import re
import statistics
import sys
import unicodedata
import urllib.request
from pathlib import Path


def normalize(text):
    text = unicodedata.normalize("NFKC", text)
    text = text.translate(str.maketrans("يك٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "یک01234567890123456789"))
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^\w]+", " ", text.casefold()).split())


def error(ref, hyp):
    if not ref:
        raise ValueError("Missing reference text")
    row = list(range(len(hyp)+1))
    for i, a in enumerate(ref, 1):
        prev, row = row, [i]
        for j, b in enumerate(hyp, 1):
            row.append(min(row[-1]+1, prev[j]+1, prev[j-1]+(a != b)))
    return round(100*row[-1]/len(ref), 2)


def run(path):
    ref = normalize(path.with_suffix(".txt").read_text(encoding="utf-8-sig"))
    req = urllib.request.Request("http://127.0.0.1:8765/transcribe", path.read_bytes(),
                                 {"X-Lab": "1", "Content-Type": "application/octet-stream"})
    runs = []
    for _ in range(4):
        with urllib.request.urlopen(req, timeout=300) as response:
            runs.append(json.load(response))
    hyp = normalize(runs[1]["text"])
    return dict(file=path.name, wer_pct=error(ref.split(), hyp.split()),
                cer_pct=error(ref.replace(" ", ""), hyp.replace(" ", "")),
                **{k: round(statistics.median(r[k] for r in runs[1:]), 4)
                   for k in ("seconds", "inference", "rtf", "total", "cpu", "rss_mib")})


if __name__ == "__main__":
    assert error("abc", "abd") == 33.33
    assert normalize("مي‌روم، ۳") == "می روم 3"
    if len(sys.argv) < 2:
        sys.exit("Supply audio paths and matching .txt files")
    print(json.dumps([run(Path(p)) for p in sys.argv[1:]], indent=2))
