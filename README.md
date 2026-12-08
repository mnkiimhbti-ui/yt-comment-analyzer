# YouTube Comment Analyzer

Paste a YouTube link and get a breakdown of the comments: sentiment, themes, complaints, questions, requests, buying intent and action items.

## Run it in the browser (nothing to install)

Hosted free on Streamlit Community Cloud, straight from this repo.

1. Go to share.streamlit.io and sign in with GitHub.
2. Click **Create app**, then **Deploy a public app from GitHub**.
3. Pick this repo, branch `main`, main file `app.py`. Click **Deploy**.
4. Once it's up: app menu (three dots), **Settings**, **Secrets**, and paste:

```
ANTHROPIC_API_KEY = "sk-ant-..."
YOUTUBE_API_KEY = "AIza..."
APP_PASSWORD = "pick-something"
```

All three are optional. Keys saved here stay on the server and never reach the browser. `APP_PASSWORD` stops anyone who finds the link from using your API credits.

### Keys

* **Anthropic key**: turns on the AI read (themes, complaints, questions, requests, action items, and an answer to your custom question). Handles Hindi and Hinglish properly. Get one at console.anthropic.com.
* **YouTube Data API key**: strongly recommended on the cloud, because YouTube sometimes blocks the no-key mode from cloud servers. Free from Google Cloud Console: create a project, enable "YouTube Data API v3", create an API key. The free quota covers roughly 100k comments a day.

## Run it locally instead

```
pip install -r requirements.txt
streamlit run app.py
```

## What you get

* **AI read**: summary, themes with share and real example comments, praise, complaints, recurring questions, requests, purchase intent and brand talk, action items. Downloadable as JSON.
* **Sentiment**: split by count and by likes (what the most-agreed comments feel), plus comment volume over time.
* **Keywords**: top words and phrases, and a search box to check how people talk about a specific brand or word.
* **Top comments**: most liked positive and negative, most replied to.
* **Questions**: every comment that reads like a question, sorted by likes.
* **Raw data**: full table, downloadable as CSV.

## Notes

* Only the top 600 comments by likes go to Claude, which keeps each run cheap (a few cents).
* The basic sentiment model is English-only, so Hinglish comments often show as Neutral there. The AI read does not have this problem.
