// Tells the page which keys live on the server (never the keys themselves).

export default function handler(req, res) {
  const needsPassword = !!process.env.APP_PASSWORD;
  const ok = !needsPassword || req.headers["x-app-password"] === process.env.APP_PASSWORD;
  res.setHeader("cache-control", "no-store");
  res.status(200).json({
    backend: true,
    needsPassword,
    authed: ok,
    youtube: ok && !!process.env.YOUTUBE_API_KEY,
    gemini: ok && !!process.env.GEMINI_API_KEY,
    claude: ok && !!process.env.ANTHROPIC_API_KEY,
  });
}
