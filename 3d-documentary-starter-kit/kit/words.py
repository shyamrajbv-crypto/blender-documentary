"""words.py: when does every word of a recording begin? The picture of a word = its start in seconds x 24."""
import json, os, sys


def words(path):
    if not os.path.isfile(path): sys.exit(f"There is no file {path}")
    try: from faster_whisper import WhisperModel
    except ImportError: sys.exit(f'The free speech reader is missing: "{sys.executable}" -m pip install faster-whisper')
    S, _ = WhisperModel("small", device="cpu", compute_type="int8").transcribe(path, word_timestamps=True); L = [dict(word=w.word.strip(), start=round(w.start, 2), end=round(w.end, 2), picture=int(w.start * 24) + 1) for s in S for w in s.words]
    out = os.path.splitext(path)[0] + ".words.json"; open(out, "w", encoding="utf8").write("[\n" + ",\n".join(json.dumps(w, ensure_ascii=False) for w in L) + "\n]\n"); print(f"{len(L)} words -> {out}")
