"""Turn a text script into one mp3 with Deepgram text-to-speech (key from env DEEPGRAM_API_KEY).
Usage: python make_audio.py script.txt out.mp3 [model] [max_chunks]"""
import os, subprocess, sys, tempfile
import requests

URL = "https://api.deepgram.com/v1/speak"


def chunks(text, limit=1700):
    out, cur = [], ""
    for para in [p.strip() for p in text.split("\n") if p.strip() and not p.startswith("#")]:
        while len(para) > limit:
            cut = para.rfind(". ", 0, limit) + 1 or limit
            out.append(para[:cut].strip()); para = para[cut:].strip()
        if len(cur) + len(para) + 1 > limit:
            out.append(cur); cur = para
        else:
            cur = (cur + "\n" + para).strip()
    if cur:
        out.append(cur)
    return out


def main():
    src, dst = sys.argv[1], sys.argv[2]
    model = sys.argv[3] if len(sys.argv) > 3 else "aura-2-thalia-en"
    limit = int(sys.argv[4]) if len(sys.argv) > 4 else 0
    key = os.environ["DEEPGRAM_API_KEY"]
    parts = chunks(open(src, encoding="utf-8").read())
    if limit:
        parts = parts[:limit]
    tmp = tempfile.mkdtemp()
    names = []
    for i, p in enumerate(parts):
        r = requests.post(URL, params={"model": model, "encoding": "mp3"},
                          headers={"Authorization": f"Token {key}"}, json={"text": p}, timeout=120)
        if r.status_code != 200:
            sys.exit(f"chunk {i}: HTTP {r.status_code} {r.text[:200]}")
        f = os.path.join(tmp, f"{i:03d}.mp3")
        open(f, "wb").write(r.content); names.append(f)
        print(f"chunk {i + 1}/{len(parts)} ok", flush=True)
    lst = os.path.join(tmp, "list.txt")
    open(lst, "w").write("".join(f"file '{n}'\n" for n in names))
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", dst], check=True)


if __name__ == "__main__":
    main()
