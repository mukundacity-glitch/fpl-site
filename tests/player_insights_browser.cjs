const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const { chromium } = require('playwright');

const html = execFileSync('python3', ['-c', 'from vortex_web import web_html; print(web_html())'], {
  encoding: 'utf8',
  maxBuffer: 4 * 1024 * 1024,
});
const teams = [{ id: 1, name: 'Arsenal', short_name: 'ARS' }];
const players = Array.from({ length: 800 }, (_, index) => ({
  id: index + 1, name: `Player ${index + 1}`, team: 'ARS', team_short: 'ARS', team_id: 1,
  element_type: 3, position: 'MID', price_tenths: 80, minutes: 1000,
  goals_scored: index % 10, status: 'a', has_temporary_code: true,
  weeks: Array.from({ length: 8 }, (_, week) => ({ gw: 17 + week, xpts: 4 + week, xmins: 80 })),
}));

(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 390, height: 844 }, serviceWorkers: 'block' });
    const errors = [];
    const advancedRequests = [];
    const catalogRequests = [];
    const forecastRequests = [];
    let insightAssets = 0;
    page.on('pageerror', error => errors.push(error.message));
    await page.route('**/*', route => {
      const url = new URL(route.request().url());
      if (url.hostname !== 'vortex.test') return route.abort();
      if (url.pathname === '/') return route.fulfill({ body: html, contentType: 'text/html' });
      if (['/player-insights.js', '/player-insights.css', '/enhancements.js', '/design-system.css'].includes(url.pathname)) {
        if (url.pathname.startsWith('/player-insights')) insightAssets++;
        return route.fulfill({ path: 'ui_upgrade' + url.pathname });
      }
      if (url.pathname === '/api/catalog') {
        catalogRequests.push(url.href);
        return route.fulfill({ json: { gw: 16, teams, players } });
      }
      if (url.pathname === '/api/player-advanced-stats') {
        advancedRequests.push(url.href);
        return advancedRequests.length === 1
          ? route.fulfill({ status: 503, json: { error: 'Unavailable' } })
          : route.fulfill({ json: { players: { 1: { mins: 1000, goals: 20 } }, teams: { 1: { goals: 30 } } } });
      }
      if (url.pathname === '/api/players' && url.searchParams.get('horizon') === '8' && url.searchParams.get('view') === 'insights') {
        forecastRequests.push(url.href);
        if (forecastRequests.length === 1) return route.fulfill({ json: { players: [] } });
        if (forecastRequests.length === 2) {
          return route.fulfill({ json: { players: [{
            id: 1, weeks: [{ gw: 17, xpts: null, xmins: null }],
            diagnostics: [{ reason: 'The forecast edition failed verification.' }],
          }] } });
        }
        return route.fulfill({ json: { gw: 17, players } });
      }
      return route.fulfill({ status: 404, json: {} });
    });

    await page.goto('https://vortex.test/');
    assert.equal(insightAssets, 0, 'Insights assets should load only when the tab opens');
    assert.equal(advancedRequests.length, 0);
    const insightButton = page.locator('[data-tab="playerinsights"]');
    await insightButton.click();
    await page.getByText('Some statistics could not load.').waitFor();
    assert.equal(await page.locator('#vxInsTbody tr').count(), 25);
    assert.equal(catalogRequests.length, 1, 'Insights should share the startup catalog request');

    // A failed upstream must settle, leaving navigation and manual retry available.
    await page.waitForTimeout(500);
    assert.equal(advancedRequests.length, 1);
    await page.locator('#vxInsRefreshBtn').click();
    await page.locator('#vxInsTbody tr').first().getByText('Player 1', { exact: true }).waitFor();
    assert.equal(advancedRequests.length, 2);
    await page.locator('#vxInsSearch').fill('Player 800');
    await page.locator('#vxInsTbody').getByText('Player 800', { exact: true }).waitFor();
    assert.equal(await page.locator('#vxInsTbody tr').count(), 1);
    await page.locator('#vxInsSearch').fill('');
    await page.locator('[data-ins-entity="teams"]').click();
    await page.locator('#vxInsTbody').getByText('Arsenal', { exact: true }).waitFor();

    await page.locator('#vxInsBtnPred').click();
    await page.locator('#vxFcRetry').waitFor();
    await page.locator('#vxFcRetry').click();
    await page.getByText('The forecast edition failed verification.').waitFor();
    await page.locator('#vxFcRetry').click();
    await page.locator('th').getByRole('button', { name: 'GW 24' }).waitFor();
    assert.equal(await page.locator('#vxForecastPanel tbody tr').count(), 25);
    await page.locator('#vxFcNext').click();
    await page.getByText('Page 2 of 32', { exact: true }).waitFor();
    assert.equal(forecastRequests.length, 3);
    await page.locator('[data-tab="pitch"]').click();
    await insightButton.click();
    await page.locator('#vxFcNext').waitFor();
    assert.equal(forecastRequests.length, 3, 'Reopening uses the recent forecast result');
    assert.equal(insightAssets, 2);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.locator('#vxInsBtnStats').click();
    await page.locator('#vxInsTbody').getByText('Arsenal', { exact: true }).waitFor();
    assert.deepEqual(errors, []);
    console.log('Player Insights browser checks passed');
  } finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
