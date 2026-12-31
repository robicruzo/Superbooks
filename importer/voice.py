"""Reads sentences aloud with Kokoro. Superbooks keeps one of these running while someone listens.

    python voice.py get      downloads the voices, once
    python voice.py          then takes a line of JSON for each sentence, and answers each with one:
                             {"id": 1, "text": "…", "voice": "bf_emma", "rest": 0.3, "to": "/a/file"}  →  {"id": 1, "seconds": 4.2, "words": [["The", 0.03], …]}

"words" has when each word begins.
It ends when nobody is there to ask any more. Nothing here goes online but "get"."""
import json, os, sys

REPO, VERSION = "mlx-community/Kokoro-82M-bf16", "a71e4d38b236d968966a2002c4c895dbd12b1c3c"
VOICES = ("bf_emma", "bm_george", "bm_fable", "af_heart", "am_michael")
FILES = ["config.json", "kokoro-v1_0.safetensors", *(f"voices/{v}.safetensors" for v in VOICES)]
RATE = 24_000


def get():
    from huggingface_hub import snapshot_download
    snapshot_download(REPO, revision=VERSION, allow_patterns=FILES)


def trimmed(sound, np):
    """Without the silence around it, which differs from one sentence to the next."""
    loud = np.flatnonzero(np.abs(sound) > 0.008)
    if not len(loud): return sound[:0], 0
    start = max(0, int(loud[0]) - RATE // 40)
    return sound[start:loud[-1] + RATE // 16], start


def timed(parts):
    """When each word begins, in seconds from the start of the first part. "parts" has each part's words and how many samples it lasts."""
    out, before = [], 0
    for tokens, length in parts:
        out += [[t.text, before / RATE + t.start_ts] for t in tokens or [] if t.text and getattr(t, "start_ts", None) is not None]
        before += length
    return out


def teach(lexicon):
    """The dictionary has "deny" but not "denied". The library would make it from "deni", which is a name:
    "DEN-eed". Others it guesses from their letters. So they're made from the word in -y first, as the library makes "played" from "play"."""
    known = lexicon.stem_ed
    def stem_ed(word, tag, stress, ctx):
        if len(word) > 4 and word.endswith("ied") and lexicon.is_known(word[:-3] + "y", tag):
            said, rating = lexicon.lookup(word[:-3] + "y", tag, stress, ctx)
            if said: return lexicon._ed(said), rating
        return known(word, tag, stress, ctx)
    lexicon.stem_ed = stem_ed


def main():
    # What the libraries print goes with the errors, so that only answers come out here.
    out = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)
    say = lambda what: (out.write(json.dumps(what) + "\n"), out.flush())
    import numpy as np, soundfile
    from mlx_audio.tts.utils import load_model
    model = load_model(REPO, revision=VERSION, allow_patterns=FILES)      # or it looks for the voices that weren't downloaded
    say({"ready": True})
    taught = set()
    for line in sys.stdin.buffer:
        ask = json.loads(line)
        try:
            if (lang := ask["voice"][0]) not in taught:
                teach(model._get_pipeline(lang).g2p.lexicon)
                taught.add(lang)
            # As model.generate does it, which leaves out when the words begin.
            pipeline = model._get_pipeline(lang)
            pipeline.voices = {}
            parts = [(r.tokens, np.asarray(r.audio, dtype=np.float32).reshape(-1)) for r in pipeline(ask["text"], voice=ask["voice"]) if r.audio is not None]
            sound, start = trimmed(np.concatenate([a for _, a in parts]), np) if parts else (np.zeros(0, dtype=np.float32), 0)
            if not len(sound): raise ValueError("no sound")
            sound = np.concatenate([sound, np.zeros(int(RATE * ask["rest"]), dtype=np.float32)])
            # 64 kbit/s, about 30 MB an hour.
            soundfile.write(ask["to"], np.clip(sound, -1, 1), RATE, format="MP3", subtype="MPEG_LAYER_III", bitrate_mode="CONSTANT", compression_level=0.64)
            say({"id": ask["id"], "seconds": len(sound) / RATE, "words": [[w, round(max(0, at - start / RATE), 2)] for w, at in timed((t, len(a)) for t, a in parts)]})
        except Exception as e:
            say({"id": ask["id"], "error": f"{type(e).__name__}: {e}"[:300]})


if __name__ == "__main__":
    get() if sys.argv[1:] == ["get"] else main()
