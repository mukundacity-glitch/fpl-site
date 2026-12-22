const express = require('express');
const cors = require('cors');
const fs = require('fs');
const path = require('path');

const app = express();
app.disable('x-powered-by');
const PORT = Number(process.env.PORT) || 3000;
const HOST = '0.0.0.0';
const ROOT = __dirname;
const PUBLIC_DIR = path.join(ROOT, 'public');
const DATA_DIR = path.join(ROOT, 'data');

const ALLOWED_ORIGINS = new Set(
  (process.env.VORTEX_ALLOWED_ORIGINS || '')
    .split(',')
    .map((o) => o.trim())
    .filter(Boolean)
);
app.use(
  cors({
    origin: (origin, cb) => cb(null, !origin || ALLOWED_ORIGINS.has(origin)),
  })
);
app.use((_req, res, next) => {
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('Referrer-Policy', 'no-referrer');
  next();
});

function readJsonFile(filePath) {
  return JSON.parse(fs.readFileSync(filePath, 'utf8'));
}

function getForecastPath() {
  const configured = process.env.VORTEX_FDR_FILE;
  if (!configured) {
    return path.join(DATA_DIR, 'fdr', 'forecasts.json');
  }
  const resolved = path.resolve(ROOT, configured);
  if (resolved.startsWith(DATA_DIR + path.sep)) {
    return resolved;
  }
  return path.join(DATA_DIR, 'fdr', 'forecasts.json');
}

function getLocalFplFallback(reqUrl) {
  const cleanPath = (reqUrl || '').split('?')[0].replace(/\/+$/, '');
  if (cleanPath === '/bootstrap-static') {
    return path.join(DATA_DIR, 'fpl_api', 'bootstrap.json');
  }
  if (cleanPath === '/fixtures') {
    return path.join(DATA_DIR, 'fpl_api', 'fixtures.json');
  }
  const liveMatch = cleanPath.match(/^\/event\/(\d{1,2})\/live$/);
  if (liveMatch) {
    const gw = Number(liveMatch[1]);
    if (gw >= 1 && gw <= 38) {
      return path.join(DATA_DIR, 'fpl_api', 'live', `GW${gw}.json`);
    }
  }
  return null;
}

// Local repository datasets from the canonical data branch
app.get('/local-data/forecasts', (_req, res) => {
  try {
    res.json(readJsonFile(getForecastPath()));
  } catch (err) {
    console.error('Failed to read forecasts.json:', err.message);
    res.status(500).json({ error: 'Forecast data unavailable' });
  }
});

app.get('/local-data/bootstrap', (_req, res) => {
  try {
    res.json(readJsonFile(path.join(DATA_DIR, 'fpl_api', 'bootstrap.json')));
  } catch (err) {
    console.error('Failed to read bootstrap.json:', err.message);
    res.status(500).json({ error: 'Bootstrap snapshot unavailable' });
  }
});

app.get('/local-data/fixtures', (_req, res) => {
  try {
    res.json(readJsonFile(path.join(DATA_DIR, 'fpl_api', 'fixtures.json')));
  } catch (err) {
    console.error('Failed to read fixtures.json:', err.message);
    res.status(500).json({ error: 'Fixtures snapshot unavailable' });
  }
});

app.get('/local-data/accuracy', (_req, res) => {
  try {
    res.json(readJsonFile(path.join(DATA_DIR, 'history', 'accuracy.json')));
  } catch (err) {
    console.error('Failed to read accuracy.json:', err.message);
    res.status(500).json({ error: 'Accuracy history unavailable' });
  }
});

// Proxies requests to the public FPL API with local snapshot fallback
app.use('/api', async (req, res) => {
  const safePath = req.url.startsWith('/') ? req.url : `/${req.url}`;
  if (safePath.includes('..') || !/^\/[A-Za-z0-9_\-\/?=&.%]*$/.test(safePath)) {
    return res.status(400).json({ error: 'Invalid API path' });
  }
  const targetUrl = `https://fantasy.premierleague.com/api${safePath}`;

  try {
    const response = await fetch(targetUrl, {
      headers: { 'User-Agent': 'VortexXI/1.0' },
      signal: AbortSignal.timeout(8000),
    });
    if (!response.ok) {
      throw new Error(`Upstream HTTP ${response.status}`);
    }
    const data = await response.json();
    res.set('X-Data-Source', 'live-fpl-api');
    return res.json(data);
  } catch (err) {
    const fallbackFile = getLocalFplFallback(safePath);
    if (fallbackFile && fs.existsSync(fallbackFile)) {
      try {
        const snapshot = readJsonFile(fallbackFile);
        res.set('X-Data-Source', 'local-snapshot');
        return res.json(snapshot);
      } catch (readErr) {
        console.error('Failed reading local fallback:', readErr.message);
      }
    }
    return res.status(502).json({
      error: 'Unable to fetch FPL API data and no local snapshot matches this path.',
      detail: err.message,
    });
  }
});

// Serves frontend files
app.get('/', (_req, res) => res.sendFile(path.join(PUBLIC_DIR, 'index.html')));
app.use(express.static(PUBLIC_DIR));

app.listen(PORT, HOST, () => {
  console.log(`Server running at: http://${HOST}:${PORT}`);
});