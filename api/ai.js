// Sends the analysis prompt to Gemini or Claude using the server's key.
import { authorized } from "./_auth.js";

const GEMINI_MODEL = process.env.GEMINI_MODEL || "gemini-3.5-flash";
const CLAUDE_MODEL = process.env.CLAUDE_MODEL || "claude-sonnet-5-5";

export default async function handler(req, res) {
  if (!authorized(req, res)) return;
  if (req.method !== "POST") return res.status(405).json({ error: "POST only." });
  const { prompt, provider } = req.body || {};
  if (!prompt || typeof prompt !== "string" || prompt.length > 600000)
    return res.status(400).json({ error: "Missing or oversized prompt." });

  const gKey = process.env.GEMINI_API_KEY, cKey = process.env.ANTHROPIC_API_KEY;
  const useGemini = gKey && (provider !== "claude" || !cKey);
  try {
    let text;
    if (useGemini) {
      const r = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${GEMINI_MODEL}:generateContent`, {
        method: "POST",
        headers: { "x-goog-api-key": gKey, "content-type": "application/json" },
        body: JSON.stringify({
          contents: [{ role: "user", parts: [{ text: prompt }] }],
          generationConfig: { responseMimeType: "application/json", maxOutputTokens: 8000 },
        }),
      });
      const j = await r.json().catch(() => ({}));
      if (!r.ok) return res.status(r.status).json({ error: j?.error?.message || `Gemini returned ${r.status}` });
      text = (j.candidates?.[0]?.content?.parts || []).map(p => p.text || "").join("");
      if (!text) return res.status(502).json({ error: `Gemini returned an empty answer (${j.candidates?.[0]?.finishReason || "no reason"}).` });
    } else if (cKey) {
      const r = await fetch("https://api.anthropic.com/v1/messages", {
        method: "POST",
        headers: { "x-api-key": cKey, "anthropic-version": "2023-06-01", "content-type": "application/json" },
        body: JSON.stringify({ model: CLAUDE_MODEL, max_tokens: 4000, messages: [{ role: "user", content: prompt }] }),
      });
      const j = await r.json().catch(() => ({}));
      if (!r.ok) return res.status(r.status).json({ error: j?.error?.message || `Anthropic returned ${r.status}` });
      text = (j.content || []).filter(b => b.type === "text").map(b => b.text).join("");
    } else {
      return res.status(500).json({ error: "No AI key is set on the server." });
    }
    res.status(200).json({ text, by: useGemini ? "Gemini" : "Claude" });
  } catch (e) {
    res.status(502).json({ error: String(e.message || e) });
  }
}
