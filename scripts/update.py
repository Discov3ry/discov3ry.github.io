import json, os, re, urllib.request, urllib.error
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

FEEDS = [
    ("Cointelegraph", "https://cointelegraph.com/rss/tag/bitcoin"),
    ("CoinDesk", "https://www.coindesk.com/arc/outboundfeeds/rss/"),
    ("Bitcoin Magazine", "https://bitcoinmagazine.com/.rss/full/"),
    ("Decrypt", "https://decrypt.co/feed"),
    ("Bitcoinist", "https://bitcoinist.com/feed/"),
]

MODELS = ["gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-flash-latest"]

BROWSER = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "application/rss+xml, application/xml, text/xml, */*",
}

def get(url, headers=None, data=None):
    req = urllib.request.Request(url, data=data, headers=headers or BROWSER)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()

def clean(text):
    return re.sub(r"<[^>]+>", "", text or "").strip()

headlines = []
for name, url in FEEDS:
    count = 0
    try:
        root = ET.fromstring(get(url))
        for item in root.iter("item"):
            title = clean(item.findtext("title"))
            desc = clean(item.findtext("description"))[:300]
            link = item.findtext("link") or ""
            if title:
                headlines.append({"source": name, "title": title, "summary": desc, "link": link})
                count += 1
            if count >= 8:
                break
        print("Feed ok:", name, count)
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
body = json.dumps({
    "contents": [{"parts": [{"text": prompt}]}],
    "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
}).encode()

result = None
for model in MODELS:
    try:
        url = "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent" % model
        raw = get(url, headers={"Content-Type": "application/json", "x-goog-api-key": key}, data=body)
        text = json.loads(raw)["candidates"][0]["content"]["parts"][0]["text"]
        result = json.loads(text)
        print("Model worked:", model)
        break
    except urllib.error.HTTPError as e:
        print("Model failed:", model, e.code, e.read().decode()[:300])
    except Exception as e:
        print("Model failed:", model, e)

if result is None:
    raise SystemExit("No Gemini model worked, keeping the old data file.")

result["updated"] = datetime.now(timezone.utc).isoformat()
result["sources"] = headlines[:12]

with open("data.json", "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
print("data.json written")
