"""One-off probe (no keys, read-only): is a YouTube channel / podcast reachable from this server, and can we get transcripts?

    python probe_source.py "@micha.stocks" "Micha Stocks"
"""
import json
import re
import sys
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36", "Accept-Language": "en-US,en;q=0.9"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read()


def feed_probe(url):
    print("== podcast feed", url)
    try:
        xml = get(url).decode("utf-8", "ignore")
        print("feed title:", (re.search(r"<title>(?:<!\[CDATA\[)?([^<\]]*)", xml) or [None, None])[1])
        print("links in feed header:", sorted(set(re.findall(r"https?://[^\s<>\"']+", xml.split("<item>")[0])))[:12])
        print("youtube links anywhere:", sorted(set(re.findall(r"https?://(?:www\.)?youtube\.com/[^\s<>\"')]+", xml)))[:8])
        items = re.findall(r"<item>(.*?)</item>", xml, re.S)
        print("items:", len(items))
        for it in items[:25]:
            t = re.search(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", it, re.S)
            d = re.search(r"<pubDate>(.*?)<", it)
            e = re.search(r'<enclosure[^>]*url="([^"]+)"', it)
            du = re.search(r"<itunes:duration>(.*?)<", it)
            print("  ", (d.group(1) if d else "")[:16], "|", (du.group(1) if du else ""), "|", (t.group(1).strip()[:70] if t else ""), "|", (e.group(1)[:60] if e else "no audio"))
    except Exception as e:
        print("feed failed:", type(e).__name__, str(e)[:150])


def main(handle, term):
    if len(sys.argv) > 3:
        feed_probe(sys.argv[3])
    print("== YouTube channel page", handle)
    cid = None
    try:
        page = get("https://www.youtube.com/" + urllib.parse.quote(handle, safe="@")).decode("utf-8", "ignore")
        m = re.search(r'"(?:channelId|externalId)":"(UC[\w-]{22})"', page) or re.search(r'youtube\.com/channel/(UC[\w-]{22})', page)
        cid = m.group(1) if m else None
        t = re.search(r"<title>([^<]*)", page)
        print("title:", t.group(1) if t else None, "| channel id:", cid)
    except Exception as e:
        print("channel page failed:", type(e).__name__, str(e)[:120])
    vids = []
    if cid:
        try:
            feed = get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}").decode()
            for e in re.findall(r"<entry>(.*?)</entry>", feed, re.S)[:8]:
                vids.append((re.search(r"<yt:videoId>(.*?)<", e).group(1), re.search(r"<published>(.*?)<", e).group(1)[:10], re.search(r"<title>(.*?)<", e).group(1)))
            print("recent videos:", len(vids))
            for v in vids:
                print("  ", v)
        except Exception as e:
            print("feed failed:", type(e).__name__, str(e)[:120])
    print("== Apple Podcasts search:", term)
    try:
        d = json.loads(get("https://itunes.apple.com/search?media=podcast&limit=8&term=" + urllib.parse.quote(term)))
        for r in d["results"]:
            print("  ", r["collectionName"], "|", r["artistName"], "|", r.get("feedUrl"))
        if not d["results"]:
            print("   no podcast found")
    except Exception as e:
        print("itunes failed:", type(e).__name__, str(e)[:120])
    if vids:
        print("== captions for", vids[0][0])
        try:
            from youtube_transcript_api import YouTubeTranscriptApi
            api = YouTubeTranscriptApi()
            tl = api.list(vids[0][0])
            for t in tl:
                print("   available:", t.language_code, "generated" if t.is_generated else "manual")
            tr = api.fetch(vids[0][0], languages=["he", "iw", "en"])
            text = " ".join(s.text for s in tr)
            print("   fetched chars:", len(text), "| sample:", text[:80].replace("\n", " "))
        except Exception as e:
            print("   captions failed:", type(e).__name__, str(e)[:200].replace("\n", " "))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
