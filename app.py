"""
YouTube Comment Analyzer
Paste a YouTube link, get a breakdown of what the audience is saying.

Run:  streamlit run app.py
"""

import json
import os
import re
from collections import Counter
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlparse

import pandas as pd
import requests
import streamlit as st
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

# ---------------------------------------------------------------- config

CLAUDE_MODEL = "claude-sonnet-5-5"
MAX_COMMENTS_TO_CLAUDE = 600  # top comments by likes sent for the AI read

STOPWORDS = set("""
a an the and or but if then so to of in on at for from by with about as is are was were be been being
i me my we our you your he she it its they them their this that these those there here what which who whom
whose when where why how all any both each few more most other some such no nor not only own same than too
very can will just should now do does did doing have has had having am would could also get got like one
really much even still im dont cant ive youre thats its it's i'm don't can't i've you're that's u ur pls plz
video videos channel watch watching bro sir bhai hai ki ka ke ko se ne bhi hi to na ho kya ye yeh wo woh
aur par mein me main tha thi the hain hu hoon kar karo kiya raha rahe rha nahi nhi ek koi kuch sab apne
apna aap tum hum mera meri mere tera teri unka uska jo jab tab ab bas toh hota hoti
""".split())

# ---------------------------------------------------------------- helpers


def video_id_from_url(url: str) -> str | None:
    url = url.strip()
    if re.fullmatch(r"[\w-]{11}", url):
        return url
    p = urlparse(url if "://" in url else "https://" + url)
    host = (p.hostname or "").replace("www.", "").replace("m.", "")
    if host == "youtu.be":
        return p.path.lstrip("/")[:11] or None
    if host.endswith("youtube.com"):
        if p.path == "/watch":
            return (parse_qs(p.query).get("v") or [None])[0]
        m = re.match(r"/(shorts|embed|live|v)/([\w-]{11})", p.path)
        if m:
            return m.group(2)
    return None


def parse_count(s) -> int:
    """'1.2K' -> 1200, '3M' -> 3000000, '' -> 0"""
    if isinstance(s, (int, float)):
        return int(s)
    s = str(s or "").strip().upper().replace(",", "")
    if not s:
        return 0
    mult = 1
    if s.endswith("K"):
        mult, s = 1_000, s[:-1]
    elif s.endswith("M"):
        mult, s = 1_000_000, s[:-1]
    try:
        return int(float(s) * mult)
    except ValueError:
        return 0


# ---------------------------------------------------------------- fetching


def fetch_with_api(video_id: str, api_key: str, limit: int, include_replies: bool):
    """Official YouTube Data API v3. Needs a (free) API key."""
    rows, token = [], None
    meta = {}
    r = requests.get(
        "https://www.googleapis.com/youtube/v3/videos",
        params={"part": "snippet,statistics", "id": video_id, "key": api_key},
        timeout=20,
    )
    r.raise_for_status()
    items = r.json().get("items", [])
    if items:
        sn, stt = items[0]["snippet"], items[0].get("statistics", {})
        meta = {
            "title": sn.get("title"),
            "channel": sn.get("channelTitle"),
            "published": sn.get("publishedAt"),
            "views": int(stt.get("viewCount", 0)),
            "likes": int(stt.get("likeCount", 0)),
            "comment_count": int(stt.get("commentCount", 0)),
        }

    while len(rows) < limit:
        r = requests.get(
            "https://www.googleapis.com/youtube/v3/commentThreads",
            params={
                "part": "snippet,replies",
                "videoId": video_id,
                "maxResults": 100,
                "order": "relevance",
                "textFormat": "plainText",
                "pageToken": token,
                "key": api_key,
            },
            timeout=20,
        )
        if r.status_code == 403 and "commentsDisabled" in r.text:
            raise RuntimeError("Comments are disabled on this video.")
        r.raise_for_status()
        data = r.json()
        for it in data.get("items", []):
            top = it["snippet"]["topLevelComment"]["snippet"]
            rows.append({
                "author": top.get("authorDisplayName"),
                "text": top.get("textDisplay", ""),
                "likes": top.get("likeCount", 0),
                "replies": it["snippet"].get("totalReplyCount", 0),
                "published": top.get("publishedAt"),
                "is_reply": False,
            })
            if include_replies:
                for rep in it.get("replies", {}).get("comments", []):
                    s = rep["snippet"]
                    rows.append({
                        "author": s.get("authorDisplayName"),
                        "text": s.get("textDisplay", ""),
                        "likes": s.get("likeCount", 0),
                        "replies": 0,
                        "published": s.get("publishedAt"),
                        "is_reply": True,
                    })
        token = data.get("nextPageToken")
        if not token:
            break
    return rows[:limit], meta


def fetch_without_key(video_id: str, limit: int, include_replies: bool):
    """No key needed. Reads the public comments the same way the YouTube page does."""
    from youtube_comment_downloader import SORT_BY_POPULAR, YoutubeCommentDownloader

    dl = YoutubeCommentDownloader()
    rows = []
    gen = dl.get_comments_from_url(
        f"https://www.youtube.com/watch?v={video_id}", sort_by=SORT_BY_POPULAR
    )
    for c in gen:
        if c.get("reply") and not include_replies:
            continue
        ts = c.get("time_parsed")
        rows.append({
            "author": c.get("author"),
            "text": c.get("text", ""),
            "likes": parse_count(c.get("votes")),
            "replies": parse_count(c.get("replies")),
            "published": datetime.fromtimestamp(ts, tz=timezone.utc).isoformat() if ts else None,
            "is_reply": bool(c.get("reply")),
        })
        if len(rows) >= limit:
            break
    return rows, {}


# ---------------------------------------------------------------- local analysis

_vader = SentimentIntensityAnalyzer()


def local_analysis(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["text"] = df["text"].fillna("").astype(str)
    df["compound"] = df["text"].map(lambda t: _vader.polarity_scores(t)["compound"])
    df["sentiment"] = pd.cut(
        df["compound"], [-1.01, -0.05, 0.05, 1.01], labels=["Negative", "Neutral", "Positive"]
    )
    df["is_question"] = df["text"].str.contains(r"\?|\b(?:how|kaise|kab|kya|kahan|where|when|why|which)\b", case=False, regex=True)
    df["has_devanagari"] = df["text"].str.contains(r"[ऀ-ॿ]", regex=True)
    df["words"] = df["text"].str.split().str.len()
    df["published"] = pd.to_datetime(df["published"], errors="coerce", utc=True)
    return df


def top_terms(texts, n=25):
    words = Counter()
    bigrams = Counter()
    for t in texts:
        toks = [w for w in re.findall(r"[a-zA-Zऀ-ॿ']{3,}", t.lower()) if w not in STOPWORDS]
        words.update(set(toks))
        bigrams.update({f"{a} {b}" for a, b in zip(toks, toks[1:])})
    return words.most_common(n), [b for b in bigrams.most_common(n) if b[1] > 2]


# ---------------------------------------------------------------- Claude analysis

PROMPT = """You are analysing YouTube comments for a marketer who wants to know what the audience thinks.
Comments may be in English, Hindi, Hinglish or other languages. Read them in their original language.

Video: {title}
Channel: {channel}
{focus}
Below are {n} comments (top by likes), one per line, as [likes] text.

{comments}

Return ONLY valid JSON, no prose around it, in this shape:
{{
  "summary": "3-4 sentence read of the overall audience reaction",
  "overall_sentiment": "positive | mixed | negative",
  "sentiment_split": {{"positive": int_pct, "neutral": int_pct, "negative": int_pct}},
  "themes": [
    {{"theme": "short name", "share_pct": int, "sentiment": "positive|mixed|negative",
      "what_people_say": "1-2 sentences", "example": "one real comment, verbatim, under 30 words"}}
  ],
  "praise": ["specific thing people liked", "..."],
  "complaints": ["specific criticism or frustration", "..."],
  "questions": ["recurring question the audience is asking", "..."],
  "requests": ["content or product requests / ideas", "..."],
  "purchase_intent": "what comments reveal about buying interest, brand mentions, price talk; say 'none seen' if none",
  "notable": ["anything surprising, controversial or worth acting on", "..."],
  "action_items": ["concrete next step for the creator or brand", "..."]
}}
Give 4-8 themes, sorted by share. Keep lists to the 3-7 strongest points each. Base everything on the comments; do not invent."""


def claude_analysis(df: pd.DataFrame, meta: dict, api_key: str, focus: str):
    import anthropic

    top = df.sort_values("likes", ascending=False).head(MAX_COMMENTS_TO_CLAUDE)
    lines = "\n".join(
        f"[{int(r.likes)}] " + re.sub(r"\s+", " ", r.text)[:400] for r in top.itertuples()
    )
    prompt = PROMPT.format(
        title=meta.get("title") or "unknown",
        channel=meta.get("channel") or "unknown",
        focus=f"The user specifically wants to know: {focus}\nAdd a key \"focus_answer\" with a direct answer.\n" if focus else "",
        n=len(top),
        comments=lines,
    )
    client = anthropic.Anthropic(api_key=api_key)
    msg = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=4000,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    m = re.search(r"\{.*\}", raw, re.S)
    return json.loads(m.group(0) if m else raw)


# ---------------------------------------------------------------- UI

st.set_page_config(page_title="YT Comment Analyzer", layout="wide")


def secret(name: str) -> str:
    """Read from Streamlit Cloud secrets first, then environment variables."""
    try:
        if name in st.secrets:
            return str(st.secrets[name])
    except Exception:
        pass
    return os.getenv(name, "")


# Optional password gate, so a public link can't burn your API credits.
APP_PASSWORD = secret("APP_PASSWORD")
if APP_PASSWORD and not st.session_state.get("authed"):
    st.title("YouTube Comment Analyzer")
    pw = st.text_input("Password", type="password")
    if pw:
        if pw == APP_PASSWORD:
            st.session_state["authed"] = True
            st.rerun()
        st.error("Wrong password.")
    st.stop()

st.title("YouTube Comment Analyzer")

SAVED_YT, SAVED_CLAUDE = secret("YOUTUBE_API_KEY"), secret("ANTHROPIC_API_KEY")

with st.sidebar:
    st.subheader("Settings")
    # Saved keys stay on the server and are never sent to the browser.
    if SAVED_YT:
        st.caption("YouTube API key: saved on server")
        yt_key = SAVED_YT
    else:
        yt_key = st.text_input("YouTube Data API key (optional)", type="password",
                               help="Without a key the app reads public comments directly. A key is faster and more reliable.")
    if SAVED_CLAUDE:
        st.caption("Anthropic API key: saved on server")
        claude_key = SAVED_CLAUDE
    else:
        claude_key = st.text_input("Anthropic API key (for AI themes)", type="password",
                                   help="Without it you still get sentiment, keywords, top comments and questions.")
    limit = st.slider("Max comments to pull", 100, 5000, 1000, step=100)
    include_replies = st.checkbox("Include replies", value=False)

url = st.text_input("Paste a YouTube link", placeholder="https://www.youtube.com/watch?v=...")
focus = st.text_input("Anything specific you want to know? (optional)",
                      placeholder="e.g. Do people trust the brand being promoted? What do they think of the price?")
go = st.button("Analyze", type="primary")

if go:
    vid = video_id_from_url(url)
    if not vid:
        st.error("That doesn't look like a YouTube video link.")
        st.stop()

    with st.spinner("Pulling comments..."):
        try:
            if yt_key:
                rows, meta = fetch_with_api(vid, yt_key, limit, include_replies)
            else:
                rows, meta = fetch_without_key(vid, limit, include_replies)
        except Exception as e:
            st.error(f"Couldn't fetch comments: {e}")
            st.stop()

    if not rows:
        st.warning("No comments found (comments may be off, or the video is private).")
        st.stop()

    df = local_analysis(pd.DataFrame(rows))
    st.session_state["df"], st.session_state["meta"], st.session_state["vid"] = df, meta, vid
    st.session_state["ai"] = None
    if claude_key:
        with st.spinner("Claude is reading the comments..."):
            try:
                st.session_state["ai"] = claude_analysis(df, meta, claude_key, focus)
            except Exception as e:
                st.warning(f"AI analysis failed, showing the basic analysis only. ({e})")

if "df" in st.session_state:
    df, meta, ai, vid = (st.session_state[k] for k in ("df", "meta", "ai", "vid"))

    if meta.get("title"):
        st.subheader(meta["title"])
        st.caption(f"{meta.get('channel')}  ·  {meta.get('views', 0):,} views  ·  "
                   f"{meta.get('likes', 0):,} likes  ·  {meta.get('comment_count', 0):,} comments on video")
    st.caption(f"https://www.youtube.com/watch?v={vid}")

    pos = (df["sentiment"] == "Positive").mean() * 100
    neg = (df["sentiment"] == "Negative").mean() * 100
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Comments analysed", f"{len(df):,}")
    c2.metric("Positive", f"{pos:.0f}%")
    c3.metric("Negative", f"{neg:.0f}%")
    c4.metric("Questions", f"{int(df['is_question'].sum()):,}")
    c5.metric("Total likes on comments", f"{int(df['likes'].sum()):,}")

    tabs = st.tabs(["AI read", "Sentiment", "Keywords", "Top comments", "Questions", "Raw data"])

    with tabs[0]:
        if not ai:
            st.info("Add an Anthropic API key in the sidebar and re-run to get themes, complaints, questions and action items.")
        else:
            if ai.get("focus_answer"):
                st.markdown(f"**Your question:** {ai['focus_answer']}")
            st.markdown(f"**Overall: {ai.get('overall_sentiment', '').title()}.** {ai.get('summary', '')}")
            if ai.get("themes"):
                st.markdown("#### Themes")
                th = pd.DataFrame(ai["themes"])
                st.bar_chart(th.set_index("theme")["share_pct"], horizontal=True)
                for t in ai["themes"]:
                    with st.expander(f"{t['theme']}  ({t.get('share_pct', '?')}%, {t.get('sentiment', '')})"):
                        st.write(t.get("what_people_say", ""))
                        if t.get("example"):
                            st.caption(f"e.g. “{t['example']}”")
            cols = st.columns(2)
            blocks = [("What people like", "praise"), ("Complaints", "complaints"),
                      ("Recurring questions", "questions"), ("Requests and ideas", "requests"),
                      ("Notable", "notable"), ("Action items", "action_items")]
            for i, (label, key) in enumerate(blocks):
                with cols[i % 2]:
                    st.markdown(f"#### {label}")
                    for item in ai.get(key, []) or ["Nothing stood out."]:
                        st.markdown(f"* {item}")
            st.markdown("#### Purchase intent and brand talk")
            st.write(ai.get("purchase_intent", ""))
            st.download_button("Download AI report (JSON)", json.dumps(ai, indent=2, ensure_ascii=False),
                               file_name=f"{vid}_ai_report.json")

    with tabs[1]:
        st.caption("Rule-based sentiment (VADER). Works well on English; Hinglish and Hindi often land as Neutral, "
                   "so lean on the AI read for those.")
        st.bar_chart(df["sentiment"].value_counts().reindex(["Positive", "Neutral", "Negative"]))
        st.markdown("**Like-weighted sentiment** (what the most-agreed-with comments feel)")
        w = df.groupby("sentiment", observed=False)["likes"].sum()
        st.bar_chart((w / max(w.sum(), 1) * 100).reindex(["Positive", "Neutral", "Negative"]))
        if df["published"].notna().any():
            st.markdown("**Comment volume over time**")
            daily = df.dropna(subset=["published"]).set_index("published").resample("D").size()
            st.line_chart(daily)
        if df["has_devanagari"].any():
            st.caption(f"{df['has_devanagari'].mean()*100:.0f}% of comments use Devanagari script.")

    with tabs[2]:
        words, bigrams = top_terms(df["text"])
        a, b = st.columns(2)
        with a:
            st.markdown("**Most-used words** (comments mentioning)")
            st.bar_chart(pd.Series(dict(words)).sort_values(), horizontal=True)
        with b:
            st.markdown("**Common phrases**")
            if bigrams:
                st.bar_chart(pd.Series(dict(bigrams)).sort_values(), horizontal=True)
            else:
                st.caption("No repeated phrases.")
        term = st.text_input("Search comments for a word or brand")
        if term:
            hits = df[df["text"].str.contains(re.escape(term), case=False)]
            st.caption(f"{len(hits)} comments mention “{term}”, "
                       f"{(hits['sentiment']=='Positive').mean()*100 if len(hits) else 0:.0f}% positive")
            st.dataframe(hits[["likes", "sentiment", "text"]].sort_values("likes", ascending=False),
                         use_container_width=True, hide_index=True)

    with tabs[3]:
        n = st.slider("How many", 5, 50, 15)
        s1, s2 = st.columns(2)
        with s1:
            st.markdown("**Most liked positive**")
            for r in df[df.sentiment == "Positive"].nlargest(n, "likes").itertuples():
                st.markdown(f"👍 {r.likes:,}  {r.text}")
        with s2:
            st.markdown("**Most liked negative**")
            for r in df[df.sentiment == "Negative"].nlargest(n, "likes").itertuples():
                st.markdown(f"👍 {r.likes:,}  {r.text}")
        st.markdown("**Most discussed (by replies)**")
        st.dataframe(df.nlargest(n, "replies")[["replies", "likes", "text"]], use_container_width=True, hide_index=True)

    with tabs[4]:
        q = df[df["is_question"]].sort_values("likes", ascending=False)
        st.caption(f"{len(q)} comments look like questions, sorted by likes.")
        st.dataframe(q[["likes", "replies", "text"]], use_container_width=True, hide_index=True)

    with tabs[5]:
        out = df.drop(columns=["words"])
        st.dataframe(out, use_container_width=True, hide_index=True)
        st.download_button("Download CSV", out.to_csv(index=False).encode("utf-8-sig"), file_name=f"{vid}_comments.csv")
