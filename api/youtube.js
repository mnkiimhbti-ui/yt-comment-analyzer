// Proxies the two YouTube Data API calls the page needs, adding the server's key.
import { authorized } from "./_auth.js";

const ALLOWED = new Set(["videos", "commentThreads"]);

export default async function handler(req, res) {
  if (!authorized(req, res)) return;
  const key = process.env.YOUTUBE_API_KEY;
  if (!key) return res.status(500).json({ error: { message: "YOUTUBE_API_KEY is not set on the server." } });
  const { path, ...params } = req.query;
  if (!ALLOWED.has(path)) return res.status(400).json({ error: { message: "Unsupported YouTube call." } });
  const q = new URLSearchParams({ ...params, key });
  const r = await fetch(`https://www.googleapis.com/youtube/v3/${path}?${q}`);
  const body = await r.text();
  res.status(r.status).setHeader("content-type", "application/json").send(body);
}
