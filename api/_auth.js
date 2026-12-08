// Shared check: if APP_PASSWORD is set on the server, every call must send it.
export function authorized(req, res) {
  const pw = process.env.APP_PASSWORD;
  if (!pw) return true;
  if (req.headers["x-app-password"] === pw) return true;
  res.status(401).json({ error: "Wrong or missing password." });
  return false;
}
