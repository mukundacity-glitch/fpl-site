const FPL_BASE = "https://fantasy.premierleague.com/api";
const JSON_HEADERS = { "content-type": "application/json; charset=utf-8", "cache-control": "private, max-age=60" };

async function fetchFpl(path) {
  const response = await fetch(`${FPL_BASE}${path}`, {
    headers: { "accept": "application/json", "user-agent": "FPL-Vortex-Website/1.0" },
  });
  if (!response.ok) {
    const error = new Error(`FPL API ${response.status}`);
    error.status = response.status;
    throw error;
  }
  return response.json();
}

async function onRequestGet(context) {
  const requestUrl = new URL(context.request.url);
  const entry = requestUrl.searchParams.get("entry")?.trim();
  if (!entry || !/^\d{1,10}$/.test(entry)) {
    return new Response(JSON.stringify({ error: "A numeric FPL entry ID is required." }), { status: 400, headers: JSON_HEADERS });
  }

  try {
    const [summary, history] = await Promise.all([
      fetchFpl(`/entry/${entry}/`),
      fetchFpl(`/entry/${entry}/history/`),
    ]);
    const requestedGw = Number(requestUrl.searchParams.get("gw"));
    const currentGw = Number.isInteger(requestedGw) && requestedGw > 0 ? requestedGw : Number(summary.current_event || 1);
    const picks = await fetchFpl(`/entry/${entry}/event/${currentGw}/picks/`);
    const live = await fetchFpl(`/event/${currentGw}/live/`);

    return new Response(JSON.stringify({ entry: Number(entry), gw: currentGw, summary, history, picks, live }), {
      status: 200,
      headers: JSON_HEADERS,
    });
  } catch (error) {
    const status = Number(error?.status) || 502;
    return new Response(JSON.stringify({ error: status === 404 ? "FPL manager not found." : "Could not reach the official FPL API.", status }), {
      status,
      headers: JSON_HEADERS,
    });
  }
}

module.exports = async (req, res) => {
  if (req.method !== "GET") return res.status(405).json({error:"Method not allowed"});
  const url = new URL(req.url, "https://localhost");
  const response = await onRequestGet({request:{url:url.href}});
  res.status(response.status); response.headers.forEach((v,k)=>res.setHeader(k,v));
  res.send(await response.text());
};
