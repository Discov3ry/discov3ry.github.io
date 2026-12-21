import json, os, re, urllib.request, urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

FEEDS = [
    ("CoinDesk", "https://www.coindesk.com/arc/outboundfeeds/rss/"),
    ("Cointelegraph", "https://cointelegraph.com/rss/tag/bitcoin"),
    ("Bitcoin Magazine", "https://bitcoinmagazine.com/.rss/full/"),
]

def get(url, headers=None, data=None):
    req = urllib.request.Request(url, data=data, headers=headers or {"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()

def clean(text):
    return re.sub(r"<[^>]+>", "", text or "").strip()

headlines = []
for name, url in FEEDS:
    try:
        root = ET.fromstring(get(url))
        for item in root.iter("item"):
            title = clean(item.findtext("title"))
            desc = clean(item.findtext("description"))[:300]
            link = item.findtext("link") or ""
            if title:
                headlines.append({"source": name, "title": title, "summary": desc, "link": link})
            if len([h for h in headlines if h["source"] == name]) >= 10:
                break
    except Exception as e:
        print("Feed failed:", name, e)

if not headlines:
    raise SystemExit("No headlines fetched, keeping the old data file.")

lines = "\n".join("[%d] %s: %s. %s" % (i, h["source"], h["title"], h["summary"]) for i, h in enumerate(headlines))

prompt = (
    "You are summarizing Bitcoin news for a website. Below are recent headlines and snippets from several outlets.\n\n"
    + lines +
    "\n\nReturn JSON only, with exactly these keys:\n"
    "main_topics: a list of 3 to 5 objects, each with title (short) and summary (one or two sentences), covering the main themes across the sources.\n"
    "analyst_direction: one of bullish, bearish, mixed, unclear. This is where the analysts or commentators quoted in the articles lean for the next few months. Base it only on what the articles say, never on your own forecast.\n"
    "analyst_summary: two or three sentences describing what analysts quoted in the articles expect, including any price targets they mention and who gave them.\n"
    "If the articles contain no analyst views, set analyst_direction to unclear and say so in analyst_summary."
)

key = os.environ["GEMINI_API_KEY"]
url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
body = json.dumps({
    "contents": [{"parts": [{"text": prompt}]}],
    "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
}).encode()
raw = get(url, headers={"Content-Type": "application/json", "x-goog-api-key": key}, data=body)
text = json.loads(raw)["candidates"][0]["content"]["parts"][0]["text"]
result = json.loads(text)

result["updated"] = datetime.now(timezone.utc).isoformat()
result["sources"] = headlines[:12]

with open("data.json", "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
print("data.json written")
