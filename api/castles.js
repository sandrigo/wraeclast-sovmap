// Vercel serverless function: proxies the official API so the browser avoids CORS.
// The CDN caches the response for 10 s, so all visitors share one upstream request.
const API_URL = "https://web.poecdn.com/api/endgame-castles/Conquerors%20of%20Wraeclast";

module.exports = async (req, res) => {
  try {
    const r = await fetch(API_URL, {
      headers: { "User-Agent": "conquerors-dashboard/1.0", Accept: "application/json" },
    });
    const body = await r.text();
    res.setHeader("Content-Type", "application/json; charset=utf-8");
    res.setHeader("Cache-Control", "public, s-maxage=10, stale-while-revalidate=30");
    res.status(r.status).send(body);
  } catch (e) {
    res.setHeader("Cache-Control", "no-store");
    res.status(502).json({ error: String(e && e.message || e) });
  }
};
