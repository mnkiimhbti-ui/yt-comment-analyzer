# YouTube Comment Analyzer

Paste a YouTube link and get a breakdown of the comments: sentiment, themes, complaints, questions, requests, buying intent and action items. Works with English, Hindi and Hinglish.

## How it runs

* `index.html` is the page.
* `api/` holds three small serverless functions that keep the API keys on the server, so the page works on any device with nothing to enter.
* Hosted free on Vercel, deployed straight from this repo. Every push to `main` redeploys automatically.

## Deploy on Vercel (one time)

1. Go to vercel.com and sign up with GitHub.
2. **Add New**, **Project**, import `yt-comment-analyzer`. Leave every build setting as it is.
3. Before clicking Deploy, open **Environment Variables** and add:

| Name | Value |
|---|---|
| `YOUTUBE_API_KEY` | your YouTube Data API v3 key |
| `GEMINI_API_KEY` | your Gemini key from aistudio.google.com |
| `APP_PASSWORD` | any password (recommended, so strangers can't use your quota) |
| `ANTHROPIC_API_KEY` | optional, if you want Claude instead of Gemini |

4. Click **Deploy**. You get a link like `yt-comment-analyzer.vercel.app`.

To change a key later: Project, **Settings**, **Environment Variables**, edit, then **Deployments**, latest one, **Redeploy**.

## Keys

* **YouTube Data API key**: Google Cloud Console, create a project, enable "YouTube Data API v3", Credentials, Create credentials, API key. Free quota covers roughly 100k comments a day. Since the key now lives on the server, under its restrictions choose **API restrictions: YouTube Data API v3** (not website restrictions).
* **Gemini API key (free)**: aistudio.google.com, Get API key. Free tier inputs may be used by Google to improve its products.
* **Anthropic API key (optional)**: console.anthropic.com. A few cents per run.

## What you get

* **AI read**: summary, sentiment split, themes with share and real example comments, praise, complaints, recurring questions, requests, purchase intent and brand talk, notable points, action items, and a direct answer to your own question. Copy as text.
* **Top comments**: most liked, most replied to, top positive and negative.
* **Questions**: every comment that reads like a question, most liked first.
* **Keywords**: top words and phrases, plus search for any word or brand.
* **Activity**: comments per day.
* **All comments**: full table, downloadable as CSV.

## Without the backend

Opened somewhere without the `api/` functions (for example GitHub Pages), the page falls back to keys entered under **API keys** and saved in that browser.

## Notes

* Only the top 600 comments by likes go to the AI.
* The positive/negative tags outside the AI tab come from a quick word list. The AI read is the accurate one.
* `streamlit-version/` is an older Streamlit build of the same tool, not used by the site.
