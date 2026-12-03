#!/usr/bin/env python3
"""
Viral Story Radar — 24/7 Automated @KhonNhuCho-Style Story Miner
Runs hourly or daily via GitHub Actions or local cron.
Dependencies: pip install feedparser requests
"""
import os, re, json, datetime
import feedparser, requests

MIN_SCORE = 3
WEBHOOK_URL = os.environ.get("DISCORD_WEBHOOK_URL", "")  # Optional Discord webhook

FEEDS = [
    ("BBC Europe", "https://feeds.bbci.co.uk/news/world/europe/rss.xml"),
    ("Guardian Europe", "https://www.theguardian.com/world/europe-news/rss"),
    ("Notes From Poland", "https://notesfrompoland.com/feed/"),
    ("BBC US & Canada", "https://feeds.bbci.co.uk/news/world/us_and_canada/rss.xml"),
    ("Guardian US", "https://www.theguardian.com/us-news/rss"),
    ("SCMP People & Culture", "https://www.scmp.com/rss/318202/feed"),
    ("SoraNews24", "https://soranews24.com/feed/"),
    ("Japan Today", "https://japantoday.com/feed/atom"),
    ("The Japan Times", "https://japantimes.co.jp/feed/"),
    ("UPI Odd News", "https://rss.upi.com/news/odd_news.rss"),
    ("r/nottheonion", "https://www.reddit.com/r/nottheonion/.rss"),
    ("r/todayilearned", "https://www.reddit.com/r/todayilearned/.rss"),
]

POLITICS_RE = re.compile(r"\b(election|parliament|senate|tariff|prime minister|diplomacy|ceasefire|gdp|inflation)\b", re.I)
COLLISION_RE = re.compile(r"(\d+|million|thousand|years|hours|arrested|sued|stole|fake|banned|fired|viral|accidentally|refused|loophole)", re.I)
NORMALCY_RE = re.compile(r"(apology|mailed|returned|hired|recruited|never flown|dismantles|filmed himself|strangers vote|hoax|loophole|glitch|spite|refund)", re.I)
VISUAL_RE = re.compile(r"(video|footage|cctv|photo|image|camera|mirror|filmed|clip|app|bouquet|card|glasses|watch)", re.I)
BAIT_RE = re.compile(r"(hr|boss|wife|husband|ai|lawyer|illegal|police|gamer|gaming|scam|rich|million|refund|thief|pokemon|interview)", re.I)

def score_entry(title, summary, has_media):
    text = f"{title} {summary}"
    if POLITICS_RE.search(text):
        return None
    checks = {
        "collision": bool(COLLISION_RE.search(text)),
        "normalcy_flip": bool(NORMALCY_RE.search(text)),
        "visual_proof": has_media or bool(VISUAL_RE.search(text)),
        "comment_bait": bool(BAIT_RE.search(text)),
    }
    score = sum(checks.values())
    hook = " ".join(title.split()[:12]).rstrip(",:;-") + "."
    return {"score": score, "checks": checks, "hook": hook}

DB_PATH = "data/stories_db.json"
STOP_WORDS = {"the","and","for","with","after","that","this","from","into","over","his","her","who","has","was","are","how","why","man","woman"}

def title_tokens(title):
    return {w for w in re.sub(r"[^a-z0-9\s]", "", title.lower()).split() if len(w) > 2 and w not in STOP_WORDS}

def similar(t1, t2):
    a, b = title_tokens(t1), title_tokens(t2)
    return (len(a & b) / min(len(a), len(b))) >= 0.55 if a and b else False

def main():
    os.makedirs("data", exist_ok=True)
    archive = []
    if os.path.exists(DB_PATH):
        with open(DB_PATH, encoding="utf-8") as f:
            archive = json.load(f)

    new_hits = []
    for name, url in FEEDS:
        feed = feedparser.parse(url)
        for entry in feed.entries[:15]:
            title = entry.get("title", "").strip()
            link = entry.get("link", "").strip()
            summary = re.sub(r"<[^>]+>", " ", entry.get("summary", ""))[:240]
            has_media = bool(entry.get("media_thumbnail") or entry.get("enclosures"))
            res = score_entry(title, summary, has_media)
            if not res or res["score"] < MIN_SCORE:
                continue

            match = next((x for x in archive if x["url"] == link or any(l["url"] == link for l in x.get("links", [])) or similar(x["title"], title)), None)
            if match:
                if link and not any(l["url"] == link for l in match.get("links", [])):
                    match.setdefault("links", [{"label": match["source"], "url": match["url"]}]).append({"label": name, "url": link})
            else:
                story = {
                    "id": f"gh-{abs(hash(link)) % 10**9}",
                    "source": name,
                    "region": "Global",
                    "title": title,
                    "summary": summary,
                    "url": link,
                    "links": [{"label": name, "url": link}],
                    "score": res["score"],
                    "customHook": res["hook"],
                    "hasImage": has_media,
                    "pubDate": datetime.datetime.utcnow().isoformat() + "Z"
                }
                archive.insert(0, story)
                new_hits.append(story)

    with open(DB_PATH, "w", encoding="utf-8") as f:
        json.dump(archive, f, indent=2, ensure_ascii=False)
    print(f"Cloud archive updated: +{len(new_hits)} new stories ({len(archive)} total stored in {DB_PATH}).")

    if WEBHOOK_URL and new_hits:
        lines = [f"**[{w['score']}/4] {w['source']}** — {w['customHook']}\n<{w['url']}>" for w in new_hits[:5]]
        requests.post(WEBHOOK_URL, json={"content": "🔥 **New Viral Story Radar Finds:**\n\n" + "\n\n".join(lines)}, timeout=15)

if __name__ == "__main__":
    main()
