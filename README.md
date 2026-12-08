# YouTube Comment Analyzer

Paste a YouTube link and get a breakdown of the comments: sentiment, themes, complaints, questions, requests, buying intent and action items. Works with English, Hindi and Hinglish.

**Live page:** https://mnkiimhbti-ui.github.io/yt-comment-analyzer/

It's a single web page (`index.html`) hosted on GitHub Pages. Nothing to install, no server.

## Turn on GitHub Pages (one time)

Repo **Settings**, then **Pages**. Under "Build and deployment", Source: **Deploy from a branch**, Branch: **main**, folder **/ (root)**. Save. The link is live in a minute or two.

## Keys

Click **API keys** on the page. Keys are saved in your browser only (localStorage). They are never stored in this repo and are only sent to YouTube and Anthropic.

* **YouTube Data API key (required)**: Google Cloud Console, create a project, enable "YouTube Data API v3", Credentials, Create credentials, API key. Free quota covers roughly 100k comments a day. Recommended: under the key's restrictions, set "Website restrictions" to `https://mnkiimhbti-ui.github.io/*` so nobody else can use it.
* **Gemini API key (free)**: turns on the AI read. aistudio.google.com, Get API key. Free tier inputs may be used by Google to improve its products.
* **Anthropic API key (optional)**: use Claude instead of Gemini. console.anthropic.com. Each run sends the top 600 comments by likes, a few cents per run.

## What you get

* **AI read**: summary, sentiment split, themes with share and real example comments, praise, complaints, recurring questions, requests, purchase intent and brand talk, notable points, action items, and a direct answer to your own question. Copy as text.
* **Top comments**: most liked, most replied to, top positive and negative.
* **Questions**: every comment that reads like a question, most liked first.
* **Keywords**: top words and phrases, plus search for any word or brand.
* **Activity**: comments per day.
* **All comments**: full table, downloadable as CSV.

## Notes

* The positive/negative tags outside the AI tab come from a quick word list. The AI read is the accurate one.
* `app.py` is an older Streamlit version of the same tool, kept for running locally. The web page doesn't need it.
