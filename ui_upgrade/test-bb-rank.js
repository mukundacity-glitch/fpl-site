(() => {
  'use strict';
  if (!window.VX_UI_TEST_BB) return;

  const tplCache = new Map();
  const tplPending = new Set();
  const ladderCache = new Map();
  const ladderPending = new Set();
  let subMode = 'post';
  let isPointerHoveringChart = false;

  const fmtInt = (n) => (Number.isFinite(Number(n)) ? Math.round(Number(n)).toLocaleString('en-US') : '—');
  const fmtSignedPts = (n) => {
    if (!Number.isFinite(Number(n))) return '—';
    const v = Math.round(Number(n));
    return (v > 0 ? '+' : '') + v;
  };
  const fmtCompactRank = (n) => {
    if (!Number.isFinite(Number(n)) || Number(n) <= 0) return '—';
    const r = Math.round(Number(n));
    if (r >= 1000000) {
      const m = r / 1000000;
      return (m >= 10 || Math.abs(m - Math.round(m)) < 0.05 ? Math.round(m) : m.toFixed(1)) + 'M';
    }
    if (r >= 1000) {
      const k = r / 1000;
      return (k >= 100 || Math.abs(k - Math.round(k)) < 0.05 ? Math.round(k) : k.toFixed(1)) + 'k';
    }
    return String(r);
  };
  const fmtTierLabel = (n) => {
    if (!Number.isFinite(Number(n)) || n <= 0) return '—';
    if (n === 1) return '#1';
    if (n >= 1000000) return Math.round(n / 1000000) + 'M';
    if (n >= 1000) return Math.round(n / 1000) + 'K';
    return String(n);
  };

  function safeEsc(val) {
    if (typeof esc === 'function') return esc(val);
    return String(val ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function fetchSupportingData(gw) {
    if (!gw) return;
    const tplHit = tplCache.get(gw);
    if (!tplPending.has(gw) && (!tplHit || Date.now() - tplHit.at > 300000)) {
      tplPending.add(gw);
      api('/api/rivals/template-team/10000', { timeout: 25000, retries: 0 })
        .then((d) => {
          if (d && Array.isArray(d.players)) {
            tplCache.set(gw, { data: d, at: Date.now() });
          }
        })
        .catch(() => {
          if (!tplCache.has(gw)) tplCache.set(gw, { data: null, at: Date.now() - 240000 });
        })
        .finally(() => {
          tplPending.delete(gw);
          scheduleRender();
        });
    }
    const ladHit = ladderCache.get(gw);
    if (!ladderPending.has(gw) && (!ladHit || Date.now() - ladHit.at > 300000)) {
      ladderPending.add(gw);
      api('/api/rivals/rank-ladder', { timeout: 20000, retries: 0 })
        .then((d) => {
          if (d && Array.isArray(d.tiers)) {
            ladderCache.set(gw, { data: d, at: Date.now() });
          }
        })
        .catch(() => {
          if (!ladderCache.has(gw)) ladderCache.set(gw, { data: null, at: Date.now() - 240000 });
        })
        .finally(() => {
          ladderPending.delete(gw);
          scheduleRender();
        });
    }
  }

  function readTrackerSnapshot(mid, gw) {
    const key = String(mid || '') + ':' + gw;
    const now = Date.now();
    const d = typeof vxTrack !== 'undefined' && vxTrack?.key === key ? vxTrack.data : null;
    const age =
      d && Number.isFinite(d.source_time) && Number.isFinite(d.server_time)
        ? Math.max(0, Math.floor((now - (vxTrack.received || now)) / 1000 + (d.server_time - d.source_time)))
        : null;
    const validLive =
      d &&
      String(d.id) === String(mid) &&
      Number(d.gw) === gw &&
      d.fresh === true &&
      age !== null &&
      age <= 180 &&
      (d.started === true || d.live === true || d.final === true);

    const finished = typeof vxFinalSafety !== 'undefined' ? vxFinalSafety.get(key) : null;
    const published =
      finished?.final === true && String(finished.id) === String(mid) && Number(finished.gw) === gw ? finished : null;

    const liveHit = typeof vxLiveSafety !== 'undefined' ? vxLiveSafety.get(key) : null;
    const ls = liveHit?.data;
    const liveAge =
      ls && Number.isFinite(ls.source_time) && Number.isFinite(ls.server_time)
        ? Math.max(0, (now - (liveHit.received || now)) / 1000 + ls.server_time - ls.source_time)
        : Infinity;
    const liveSafety =
      (!d || !d.final) && ls?.live === true && String(ls.id) === String(mid) && Number(ls.gw) === gw && liveAge <= 120
        ? ls
        : null;

    const source = published || liveSafety || (validLive ? d : null);
    const officialNet = Number.isInteger(published?.net)
      ? published.net
      : validLive && Number.isInteger(d.net)
      ? d.net
      : liveSafety && Number.isInteger(liveSafety.net)
      ? liveSafety.net
      : null;
    const rank = Number.isInteger(published?.rank)
      ? published.rank
      : liveSafety && Number.isInteger(liveSafety.rank) && liveSafety.rank > 0
      ? liveSafety.rank
      : validLive && Number.isInteger(d.rank) && d.rank > 0
      ? d.rank
      : null;
    const prevRank =
      Number.isInteger(source?.previous_rank) && source.previous_rank > 0
        ? source.previous_rank
        : null;
    return { source, officialNet, rank, prevRank };
  }

  function computeLineupScores(gw) {
    if (typeof state === 'undefined' || !Array.isArray(state.squad) || state.squad.length !== 15) {
      return { postNet: null, preNet: null, capPlayer: null, capPts: null, capStatus: '—' };
    }
    const byId = new Map(state.squad.map((p) => [Number(p.id), p]));
    const liveMap = state.liveMap || {};
    const pBonus = state.pBonus || {};
    const gwHist = Array.isArray(state.history?.current)
      ? state.history.current.find((r) => Number(r.event) === gw)
      : null;
    const hitCost = Math.max(
      0,
      Number(state.homeHit?.cost ?? state.homeHit ?? gwHist?.event_transfers_cost ?? 0) || 0
    );

    const anyLive =
      Object.values(liveMap).some((x) => {
        const s = x?.stats || {};
        return (+s.minutes || 0) > 0 || (+s.total_points || 0) !== 0;
      }) ||
      Object.values(state.liveFixtures || {}).some((f) => f.started || f.finished || f.finished_provisional);

    const playerPts = (p) => {
      if (!p) return 0;
      const st = liveMap[p.id]?.stats;
      if (!st) return 0;
      const actualBonus = +st.bonus || 0;
      const pb = actualBonus > 0 ? 0 : +pBonus[p.id] || 0;
      return (+st.total_points || 0) + pb;
    };

    const scoreXI = (starters, bench, cid) => {
      let total = 0;
      for (const p of starters) total += playerPts(p);
      if (state.activeChip === 'BB') {
        for (const p of bench) total += playerPts(p);
      }
      const cap = starters.find((p) => Number(p.id) === Number(cid)) || bench.find((p) => Number(p.id) === Number(cid));
      if (cap) {
        total += playerPts(cap) * (state.activeChip === 'TC' ? 2 : 1);
      }
      return total - hitCost;
    };

    const eff = typeof currentLineup === 'function' ? currentLineup() : { starters: [], bench: [] };
    const effStarters = eff.starters || [];
    const effBench = eff.bench || [];
    const effCap = typeof capId === 'function' ? Number(capId()) : Number(state.captainId || 0);

    const rawStarterIds =
      Array.isArray(state.manualStarterIds) && state.manualStarterIds.length === 11
        ? state.manualStarterIds
        : (state.lineup?.starters || []).map((p) => p.id);
    const rawBenchIds =
      Array.isArray(state.manualBenchIds) && state.manualBenchIds.length === 4
        ? state.manualBenchIds
        : (state.lineup?.bench || []).map((p) => p.id);
    const rawStarters = rawStarterIds.map((id) => byId.get(Number(id))).filter(Boolean);
    const rawBench = rawBenchIds.map((id) => byId.get(Number(id))).filter(Boolean);
    const rawCap = Number(state.captainId || state.lineup?.captain?.id || effCap);

    const postNet = anyLive && effStarters.length === 11 ? scoreXI(effStarters, effBench, effCap) : null;
    const preNet =
      anyLive && rawStarters.length === 11 ? scoreXI(rawStarters, rawBench, rawCap) : postNet;

    const activeCapId = subMode === 'pre' ? rawCap : effCap;
    const capPlayer = byId.get(activeCapId) || effStarters[0] || state.squad[0] || null;
    const capBasePts = capPlayer && anyLive ? playerPts(capPlayer) : null;
    const capMult = state.activeChip === 'TC' ? 3 : 2;
    const capPts = capBasePts !== null ? capBasePts * capMult : null;

    let capStatus = 'To Play';
    if (capPlayer) {
      const fxs = Object.values(state.liveFixtures || {}).filter(
        (f) => Number(f.team_h) === Number(capPlayer.team_id) || Number(f.team_a) === Number(capPlayer.team_id)
      );
      if (fxs.length) {
        if (fxs.every((f) => f.finished || f.finished_provisional)) capStatus = 'Played';
        else if (fxs.some((f) => f.started)) capStatus = 'Live';
      } else if (anyLive && (liveMap[capPlayer.id]?.stats?.minutes || 0) > 0) {
        capStatus = 'Played';
      }
    }

    return { postNet, preNet, capPlayer, capPts, capStatus, hitCost };
  }

  function recordRankPoint(mid, gw, prevRank, curRank, netPts) {
    const startRank = Number.isInteger(prevRank) && prevRank > 0 ? prevRank : null;
    const nowRank = Number.isInteger(curRank) && curRank > 0 ? curRank : null;
    const storageKey = mid && gw ? `vortex_bb_rank_hist_v1:${mid}:${gw}` : null;
    let saved = [];
    if (storageKey) {
      try {
        const parsed = JSON.parse(localStorage.getItem(storageKey) || '[]');
        if (Array.isArray(parsed)) {
          saved = parsed.filter((x) => x && Number.isInteger(x.rank) && x.rank > 0 && Number.isFinite(x.ts));
        }
      } catch (_) {}
    }
    if (nowRank && storageKey) {
      const last = saved[saved.length - 1];
      const now = Date.now();
      if (!last || last.rank !== nowRank || now - last.ts >= 120000) {
        saved.push({ rank: nowRank, net: Number.isInteger(netPts) ? netPts : null, ts: now });
        if (saved.length > 48) saved = saved.slice(-48);
        try {
          localStorage.setItem(storageKey, JSON.stringify(saved));
        } catch (_) {}
      }
    }

    const pts = [];
    if (startRank) {
      pts.push({ label: 'GW Start', rank: startRank, ts: 0 });
    }
    for (const item of saved) {
      const dt = new Date(item.ts);
      const hm = Number.isNaN(+dt)
        ? 'Live'
        : dt.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit', hour12: false });
      pts.push({ label: hm, rank: item.rank, ts: item.ts });
    }
    if (nowRank) {
      if (pts.length && pts[pts.length - 1].rank === nowRank && pts[pts.length - 1].label !== 'GW Start') {
        pts[pts.length - 1] = { label: 'Now', rank: nowRank, ts: Date.now() };
      } else {
        pts.push({ label: 'Now', rank: nowRank, ts: Date.now() });
      }
    }
    return { pts, startRank, nowRank };
  }

  function buildRankChartSvg(series, tone) {
    const { pts, startRank } = series;
    const W = 240;
    const H = 124;
    const padX = 10;
    const padY = 16;

    if (!pts.length || !startRank) {
      return {
        svg: `<svg class="vxBbChartSvg" viewBox="0 0 ${W} ${H}" aria-hidden="true">
          <line x1="${padX}" y1="${H / 2}" x2="${W - padX}" y2="${H / 2}" stroke="#10B981" stroke-width="2" stroke-dasharray="5 4" opacity="0.8"/>
          <text x="${W / 2}" y="${H / 2 - 10}" text-anchor="middle" fill="#CBD5E1" font-size="12.5" font-weight="700">Awaiting live rank data</text>
        </svg>`,
        coords: [],
      };
    }

    const allRanks = pts.map((p) => p.rank).concat([startRank]);
    const minR = Math.min(...allRanks);
    const maxR = Math.max(...allRanks);
    const span = Math.max(Math.round(startRank * 0.025), maxR - minR, 10);
    const topR = Math.max(1, minR - span * 0.18);
    const botR = maxR + span * 0.18;

    const yFor = (r) => {
      const t = (r - topR) / Math.max(1, botR - topR);
      return +(padY + t * (H - padY * 2)).toFixed(2);
    };
    const xFor = (idx, n) => {
      if (n <= 1) return +(W - padX).toFixed(2);
      return +(padX + (idx / (n - 1)) * (W - padX * 2)).toFixed(2);
    };

    const safeY = yFor(startRank);
    const coords = pts.map((p, i) => ({
      x: xFor(i, pts.length),
      y: yFor(p.rank),
      label: p.label,
      rank: p.rank,
      delta: startRank - p.rank,
      pct: ((startRank - p.rank) / startRank) * 100,
    }));

    let lineD = '';
    if (coords.length === 1) {
      lineD = `M ${padX} ${coords[0].y} L ${W - padX} ${coords[0].y}`;
    } else {
      lineD = coords
        .map((c, i) => {
          if (i === 0) return `M ${c.x} ${c.y}`;
          const prev = coords[i - 1];
          const mx = +((prev.x + c.x) / 2).toFixed(2);
          return `C ${mx} ${prev.y}, ${mx} ${c.y}, ${c.x} ${c.y}`;
        })
        .join(' ');
    }

    const first = coords[0];
    const last = coords[coords.length - 1];
    const areaD = `${lineD} L ${last.x} ${safeY} L ${first.x} ${safeY} Z`;

    const strokeCol = tone === 'green' ? '#10B981' : tone === 'red' ? '#F43F5E' : '#818CF8';
    const fillCol =
      tone === 'green' ? 'rgba(16, 185, 129, 0.34)' : tone === 'red' ? 'rgba(244, 63, 94, 0.32)' : 'rgba(129, 140, 248, 0.28)';
    const gridYs = [padY, +(H / 2).toFixed(1), +(H - padY).toFixed(1)];
    const gridLines = gridYs
      .map((gy) => `<line x1="${padX}" y1="${gy}" x2="${W - padX}" y2="${gy}" stroke="rgba(148, 163, 184, 0.24)" stroke-width="1" stroke-dasharray="3 3" vector-effect="non-scaling-stroke" />`)
      .join('');
    const safeLabelY = safeY > H / 2 ? +(safeY - 6).toFixed(1) : +(safeY + 12).toFixed(1);

    const svg = `<svg class="vxBbChartSvg" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="Gameweek rank trajectory compared to start rank">
      ${gridLines}
      <path d="${areaD}" fill="${fillCol}" />
      <line x1="${padX}" y1="${safeY}" x2="${W - padX}" y2="${safeY}" stroke="#10B981" stroke-width="2" stroke-dasharray="5 3" vector-effect="non-scaling-stroke" />
      <text x="${padX + 2}" y="${safeLabelY}" fill="#10B981" font-size="10" font-weight="800" opacity="0.95">Safe ${safeEsc(fmtCompactRank(startRank))}</text>
      <path d="${lineD}" fill="none" stroke="${strokeCol}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke" />
      <circle cx="${first.x}" cy="${first.y}" r="3.4" fill="#94A3B8" stroke="#FFFFFF" stroke-width="1.3" />
      <line class="vxBbCross" x1="${last.x}" y1="3" x2="${last.x}" y2="${H - 3}" stroke="#CBD5E1" stroke-width="1.4" stroke-dasharray="3 2" opacity="0" vector-effect="non-scaling-stroke" />
      <circle class="vxBbHoverDot" cx="${last.x}" cy="${last.y}" r="5.2" fill="${strokeCol}" stroke="#FFFFFF" stroke-width="2" />
    </svg>`;

    return { svg, coords, startRank, strokeCol, W, H };
  }

  function bindChartInteractions(card, chartInfo) {
    const box = card.querySelector('.vxBbChartBox');
    const tip = card.querySelector('.vxBbChartTip');
    const svg = card.querySelector('.vxBbChartSvg');
    const cross = card.querySelector('.vxBbCross');
    const dot = card.querySelector('.vxBbHoverDot');
    if (!box || !tip || !svg || !chartInfo.coords?.length) return;

    const { coords, W } = chartInfo;
    const last = coords[coords.length - 1];

    const showPoint = (pt) => {
      if (cross) {
        cross.setAttribute('x1', pt.x);
        cross.setAttribute('x2', pt.x);
        cross.setAttribute('opacity', '0.85');
      }
      if (dot) {
        dot.setAttribute('cx', pt.x);
        dot.setAttribute('cy', pt.y);
      }
      const sign = pt.delta > 0 ? '+' : pt.delta < 0 ? '−' : '';
      const pctStr = Number.isFinite(pt.pct) ? ` (${pt.pct > 0 ? '+' : ''}${pt.pct.toFixed(1)}%)` : '';
      const deltaText =
        pt.delta === 0
          ? 'At Safe Line'
          : `${pt.delta > 0 ? '↗' : '↘'} ${sign}${fmtCompactRank(Math.abs(pt.delta))}${pctStr}`;
      tip.innerHTML = `<div>${safeEsc(pt.label)} · <b>#${fmtInt(pt.rank)}</b></div><div>${safeEsc(deltaText)}</div>`;
      const pctX = (pt.x / W) * 100;
      if (pctX > 55) {
        tip.style.left = 'auto';
        tip.style.right = '2px';
      } else {
        tip.style.right = 'auto';
        tip.style.left = '2px';
      }
      tip.classList.add('is-show');
    };

    const hidePoint = () => {
      isPointerHoveringChart = false;
      tip.classList.remove('is-show');
      if (cross) cross.setAttribute('opacity', '0');
      if (dot && last) {
        dot.setAttribute('cx', last.x);
        dot.setAttribute('cy', last.y);
      }
    };

    const handleMove = (clientX) => {
      isPointerHoveringChart = true;
      const rect = svg.getBoundingClientRect();
      if (!rect.width) return;
      const relX = Math.max(0, Math.min(1, (clientX - rect.left) / rect.width)) * W;
      let nearest = coords[0];
      let bestDist = Infinity;
      for (const c of coords) {
        const dist = Math.abs(c.x - relX);
        if (dist < bestDist) {
          bestDist = dist;
          nearest = c;
        }
      }
      showPoint(nearest);
    };

    box.addEventListener('pointermove', (e) => handleMove(e.clientX));
    box.addEventListener('pointerdown', (e) => handleMove(e.clientX));
    box.addEventListener('pointerleave', hidePoint);
    box.addEventListener('pointercancel', hidePoint);
  }

  function trendArrowSvg(dir, strokeColor = 'currentColor', cls = 'vxBbTrendSvg') {
    if (dir === 'up') {
      return `<svg class="${cls}" viewBox="0 0 24 24" fill="none" stroke="${strokeColor}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/><polyline points="16 7 22 7 22 13"/></svg>`;
    }
    if (dir === 'down') {
      return `<svg class="${cls}" viewBox="0 0 24 24" fill="none" stroke="${strokeColor}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="22 17 13.5 8.5 8.5 13.5 2 7"/><polyline points="16 17 22 17 22 11"/></svg>`;
    }
    return `<svg class="${cls}" viewBox="0 0 24 24" fill="none" stroke="${strokeColor}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><polyline points="3 12 7 12 10 5 14 19 17 12 21 12"/></svg>`;
  }

  function statusVectorSvg(tone) {
    if (tone === 'green') return trendArrowSvg('up', '#FFFFFF', 'vxBbBadgeTrend');
    if (tone === 'red') return trendArrowSvg('down', '#FFFFFF', 'vxBbBadgeTrend');
    return trendArrowSvg('neutral', '#FFFFFF', 'vxBbBadgeTrend');
  }

  function targetVectorSvg() {
    return '<svg viewBox="0 0 16 16" fill="none" aria-hidden="true"><circle cx="8" cy="8" r="6.5" stroke="#EF4444" stroke-width="1.5"/><circle cx="8" cy="8" r="3.8" stroke="#EF4444" stroke-width="1.5"/><circle cx="8" cy="8" r="1.4" fill="#EF4444"/></svg>';
  }

  function computeTemplateRating(tpl) {
    if (!tpl || !Array.isArray(tpl.players) || !Array.isArray(state?.squad) || state.squad.length !== 15) {
      return { pct: null, label: 'Pending Top 10k' };
    }
    const tplMap = new Map(tpl.players.map((p) => [Number(p.id), p]));
    let matchWeight = 0;
    let totalWeight = 0;
    for (const p of tpl.players) {
      const w = Number(p.template_own_pct || 0);
      totalWeight += w;
    }
    const myIds = new Set(state.squad.map((p) => Number(p.id)));
    for (const [pid, tp] of tplMap.entries()) {
      if (myIds.has(pid)) matchWeight += Number(tp.template_own_pct || 0);
    }
    let pct;
    if (totalWeight > 0) {
      pct = Math.max(0, Math.min(100, Math.round((matchWeight / totalWeight) * 100)));
    } else {
      const overlap = state.squad.filter((p) => tplMap.has(Number(p.id))).length;
      pct = Math.round((overlap / 15) * 100);
    }
    const tag =
      pct >= 75 ? 'Very Template' : pct >= 55 ? 'Balanced Template' : pct >= 35 ? 'Part-Differential' : 'Differential';
    return { pct, label: `match with Top 10k · ${tag}` };
  }

  function buildRankMovementModel(ladder, curRank, prevRank, curTotal) {
    const fallback = { valid: false };
    const tiers = Array.isArray(ladder?.tiers)
      ? ladder.tiers.filter((t) => Number.isInteger(t.rank) && Number.isInteger(t.points)).sort((a, b) => a.rank - b.rank)
      : [];
    if (!curRank || !prevRank || !tiers.length) return fallback;

    let hiTier = null;
    let loTier = null;
    for (const t of tiers) {
      if (t.rank < curRank) hiTier = t;
      if (t.rank >= curRank && !loTier) loTier = t;
    }
    if (!hiTier) hiTier = tiers[0];
    if (!loTier) loTier = tiers[tiers.length - 1];
    if (hiTier.rank === loTier.rank && tiers.length >= 2) {
      const idx = tiers.indexOf(loTier);
      if (idx === 0) loTier = tiers[1];
      else hiTier = tiers[idx - 1];
    }
    const span = Math.max(1, loTier.rank - hiTier.rank);
    const posForRank = (r) => {
      // Lower rank (closer to hiTier) sits farther RIGHT (up to 92%), worse rank sits LEFT (down to 8%)
      const norm = (loTier.rank - r) / span;
      return Math.max(10, Math.min(90, 10 + norm * 80));
    };

    const nowPos = posForRank(curRank);
    const startPos = posForRank(prevRank);
    const fillLeft = Math.min(nowPos, startPos);
    const fillWidth = Math.max(2, Math.abs(nowPos - startPos));
    const nowTagLeft = Math.max(20, Math.min(54, nowPos));
    const startTagLeft = Math.max(44, Math.min(78, startPos));

    const ptsClear = Number.isInteger(curTotal) ? Math.max(0, curTotal - loTier.points) : null;
    const ptsAway = Number.isInteger(curTotal) ? Math.max(0, hiTier.points - curTotal) : null;

    return {
      valid: true,
      loLabel: fmtTierLabel(loTier.rank),
      hiLabel: fmtTierLabel(hiTier.rank),
      loSub: ptsClear !== null ? `${ptsClear} pts clear` : 'Lower tier',
      hiSub: ptsAway !== null ? `${ptsAway} pts away` : 'Target tier',
      nowPos,
      startPos,
      fillLeft,
      fillWidth,
      nowTagLeft,
      startTagLeft,
      curRank,
      prevRank,
    };
  }

  let renderQueued = false;
  function scheduleRender() {
    if (renderQueued) return;
    renderQueued = true;
    requestAnimationFrame(() => {
      renderQueued = false;
      renderTestBb();
    });
  }

  function renderTestBb() {
    if (!window.VX_UI_TEST_BB) return;
    const root = document.getElementById('vxDashMatches');
    if (!root) return;

    const key = typeof vxDashFixtureKey === 'function' ? vxDashFixtureKey() : 'current';
    const hit = typeof vxDashFixtureCache !== 'undefined' ? vxDashFixtureCache.get(key) : null;
    const data = hit?.data;
    const g = data?.gameweek ?? (key === 'current' ? Number(state?.gw) || null : Number(key));
    const isNext = !!data && g === data.next_gameweek;
    const isCurrent =
      !!data && Number.isInteger(g)
        ? g === data.current_gameweek
        : typeof vxDashSelected === 'function' && Number.isInteger(Number(state?.gw))
        ? vxDashSelected() === Number(state.gw)
        : false;
    const isPast =
      !!data && Number.isInteger(g) && Number.isInteger(data.current_gameweek) && g < data.current_gameweek;

    const activeCurrentGw = isCurrent && !isNext && !isPast;
    root.dataset.vxGwMode = activeCurrentGw ? 'current' : 'other';

    const existingMount = root.querySelector('#vxTestBbMount');
    if (!activeCurrentGw) {
      if (existingMount) existingMount.remove();
      return;
    }

    const listEl = root.querySelector('.vxDashMatchList');
    if (!listEl) return;

    let mount = existingMount;
    if (!mount || mount.parentElement !== listEl) {
      if (existingMount) existingMount.remove();
      mount = document.createElement('div');
      mount.id = 'vxTestBbMount';
      listEl.appendChild(mount);
    }

    const gw = Number(g || state?.gw || 1);
    const mid = String(state?.managerId || '');
    if (mid) fetchSupportingData(gw);

    if (!mid) {
      const emptyKey = `nomid:${gw}`;
      if (mount._vxKey !== emptyKey) {
        mount._vxKey = emptyKey;
        mount.innerHTML = `<section id="vxTestBbCard" class="is-neutral" aria-label="Live rank tracker">
          <div class="vxBbHero">
            <div class="vxBbHeroLeft">
              <div class="vxBbStatusRow">
                <span class="vxBbBadgeIcon">${statusVectorSvg('neutral')}</span>
                <h4 class="vxBbHeadline">CONNECT MANAGER ID FOR LIVE RANK</h4>
              </div>
              <div class="vxBbRankBlock">
                <div class="vxBbRankTop"><span class="vxBbRankKicker">LIVE RANK · GW ${gw}</span><b class="vxBbRankNum">—</b></div>
                <div class="vxBbRankDelta">Enter your FPL Manager ID on the left to track live arrow &amp; safety.</div>
              </div>
            </div>
            <div class="vxBbHeroRight">
              <div class="vxBbChartHead"><span class="vxBbChartTitle">Rank this gameweek</span></div>
              <div class="vxBbChartBox">${buildRankChartSvg({ pts: [], startRank: null }, 'neutral').svg}</div>
              <div class="vxBbChartFoot"><span>GW Start</span><span>Now</span></div>
            </div>
          </div>
        </section>`;
      }
      return;
    }

    const tr = readTrackerSnapshot(mid, gw);
    const lineScores = computeLineupScores(gw);
    const tpl = tplCache.get(gw)?.data || null;
    const ladder = ladderCache.get(gw)?.data || null;

    const src = tr.source;
    const baseNet = tr.officialNet !== null ? tr.officialNet : lineScores.postNet;
    const deltaSubs =
      lineScores.preNet !== null && lineScores.postNet !== null ? lineScores.preNet - lineScores.postNet : 0;
    const postPoints = baseNet;
    const prePoints = baseNet !== null ? baseNet + deltaSubs : lineScores.preNet;
    const activePoints = subMode === 'pre' ? prePoints : postPoints;

    const rank = tr.rank ?? (Number.isInteger(state?.entry?.summary_overall_rank) ? state.entry.summary_overall_rank : null);
    const prevGwHist = Array.isArray(state?.history?.current)
      ? state.history.current.find((r) => Number(r.event) === gw - 1)
      : null;
    const prevRank = tr.prevRank ?? (Number.isInteger(prevGwHist?.overall_rank) ? prevGwHist.overall_rank : null);
    const movement = rank && prevRank ? prevRank - rank : null;

    const exactSafety = src?.safety_verified === true && Number.isInteger(src?.safety) ? src.safety : null;
    const loBound = Number.isInteger(src?.safety_lower) ? src.safety_lower : null;
    const hiBound = Number.isInteger(src?.safety_upper) ? src.safety_upper : null;

    let tone = 'neutral';
    let headline = `Live Rank Tracker · GW ${gw}`;
    let headlineArrow = '';
    if (exactSafety !== null && activePoints !== null) {
      const margin = activePoints - exactSafety;
      tone = margin < 0 ? 'red' : 'green';
      if (margin < 0) {
        const need = Math.abs(margin);
        headline = `For Green ${need} ${need === 1 ? 'Point' : 'Points'}`;
      } else if (margin === 0) {
        headlineArrow = trendArrowSvg('up', 'currentColor', 'vxBbHeadlineArrow');
        headline = '0 Above Safety';
      } else {
        headlineArrow = trendArrowSvg('up', 'currentColor', 'vxBbHeadlineArrow');
        headline = `${margin} Above Safety`;
      }
    } else if (movement !== null) {
      if (subMode === 'pre' && activePoints !== null && loBound !== null) {
        if (activePoints < loBound) {
          tone = 'red';
          const need = Math.max(1, loBound - activePoints);
          headline = `For Green ≥${need} ${need === 1 ? 'Point' : 'Points'}`;
        } else {
          tone = movement < 0 ? 'red' : 'green';
          if (tone === 'green') {
            headlineArrow = trendArrowSvg('up', 'currentColor', 'vxBbHeadlineArrow');
            headline = 'Above Safety';
          } else {
            headline = `Safety Bound ≥${loBound} Points`;
          }
        }
      } else if (movement < 0) {
        tone = 'red';
        if (loBound !== null && activePoints !== null && loBound > activePoints) {
          const need = Math.max(1, loBound - activePoints);
          headline = `For Green ≥${need} ${need === 1 ? 'Point' : 'Points'}`;
        } else if (hiBound !== null && activePoints !== null && hiBound > activePoints) {
          const needMax = Math.max(1, hiBound - activePoints);
          headline = `For Green ≤${needMax} ${needMax === 1 ? 'Point' : 'Points'}`;
        } else {
          headline = `For Green · GW ${gw}`;
        }
      } else {
        tone = 'green';
        headlineArrow = trendArrowSvg('up', 'currentColor', 'vxBbHeadlineArrow');
        headline = 'Above Safety';
      }
    }

    const deltaPct = movement !== null && prevRank ? (movement / prevRank) * 100 : null;
    const deltaArrowSvg = movement !== null ? trendArrowSvg(movement < 0 ? 'down' : 'up', 'currentColor', 'vxBbDeltaArrow') : '';
    const deltaHtml =
      movement !== null
        ? `<span class="${movement < 0 ? 'is-neg' : 'is-pos'}">${deltaArrowSvg}<span>${fmtCompactRank(
            Math.abs(movement)
          )} (${deltaPct >= 0 ? '+' : ''}${deltaPct.toFixed(1)}%)</span></span><span>· from ${fmtCompactRank(prevRank)}</span>`
        : prevRank
        ? `<span>Start rank ${fmtCompactRank(prevRank)}</span>`
        : '<span>Awaiting published GW rank</span>';

    const safetyDisplay =
      exactSafety !== null
        ? String(exactSafety)
        : movement !== null && movement < 0 && loBound !== null
        ? `≥${loBound}`
        : movement !== null && movement >= 0 && hiBound !== null
        ? `≤${hiBound}`
        : '—';

    const safetySub =
      exactSafety !== null
        ? `Verified GW${gw} cutoff`
        : loBound !== null || hiBound !== null
        ? 'Guaranteed rank bound · tap'
        : 'Awaiting live standings';

    const tplInfo = computeTemplateRating(tpl);

    const series = recordRankPoint(mid, gw, prevRank, rank, activePoints);
    const chart = buildRankChartSvg(series, tone);

    const capPlayer = lineScores.capPlayer;
    const capImgHtml =
      capPlayer && typeof imgTag === 'function'
        ? imgTag(capPlayer, 'vxBbCapImg')
        : '<div class="vxBbCapImg" aria-hidden="true"></div>';
    const capName = capPlayer?.name || capPlayer?.web_name || 'Captain';
    const capPtsStr = lineScores.capPts !== null ? `${lineScores.capPts} Pts` : '— Pts';

    const top10kCap =
      tpl && Number.isFinite(Number(tpl.avg_captain_points)) ? Number(tpl.avg_captain_points) : null;

    let mostCapPts = null;
    const bootEvents =
      typeof HOME !== 'undefined' && Array.isArray(HOME.data?.events)
        ? HOME.data.events
        : Array.isArray(window.HOME?.data?.events)
        ? window.HOME.data.events
        : Array.isArray(state?.events)
        ? state.events
        : [];
    const curEv = bootEvents.find((e) => Number(e.id) === gw);
    const mostCapId = Number(curEv?.most_captained || 0);
    if (mostCapId && state?.liveMap?.[mostCapId]?.stats) {
      const st = state.liveMap[mostCapId].stats;
      const actualBonus = +st.bonus || 0;
      const pb = actualBonus > 0 ? 0 : +(state.pBonus?.[mostCapId] || 0);
      mostCapPts = ((+st.total_points || 0) + pb) * 2;
    }

    const barMax = Math.max(
      1,
      lineScores.capPts || 0,
      top10kCap || 0,
      mostCapPts || 0
    );
    const barRow = (lbl, val, cls) => {
      if (val === null || !Number.isFinite(val)) {
        return `<div class="vxBbBarRow is-empty"><span class="vxBbBarLbl">${lbl}</span><span class="vxBbBarTrack"><span class="vxBbBarFill ${cls}" style="width:0%"></span></span><span class="vxBbBarNum">—</span></div>`;
      }
      const w = Math.max(6, Math.min(100, (val / barMax) * 100));
      const numStr = Number.isInteger(val) ? String(val) : val.toFixed(1);
      return `<div class="vxBbBarRow"><span class="vxBbBarLbl">${lbl}</span><span class="vxBbBarTrack"><span class="vxBbBarFill ${cls}" style="width:${w.toFixed(1)}%"></span></span><span class="vxBbBarNum">${numStr}</span></div>`;
    };

    const curTotal = Number.isInteger(state?.entry?.summary_overall_points)
      ? state.entry.summary_overall_points
      : Number.isInteger(prevGwHist?.total_points) && Number.isInteger(activePoints)
      ? prevGwHist.total_points + activePoints
      : null;
    const moveModel = buildRankMovementModel(ladder, rank, prevRank, curTotal);
    const isDrop = movement !== null ? movement < 0 : tone === 'red';
    const nowArrowSvg = trendArrowSvg(isDrop ? 'down' : 'up', 'currentColor', 'vxBbNowArrow');

    const railHtml = moveModel.valid
      ? `<div class="vxBbRailWrap">
          <div class="vxBbHiTag"><small>${safeEsc(moveModel.hiSub)}</small><b>${safeEsc(moveModel.hiLabel)}</b></div>
          <div class="vxBbRailTrack">
            <span class="vxBbRailFill is-${tone === 'green' ? 'green' : 'red'}" style="left:${moveModel.fillLeft.toFixed(1)}%;width:${moveModel.fillWidth.toFixed(1)}%"></span>
            <span class="vxBbDot is-lo" style="left:8%"></span>
            <span class="vxBbDot is-start" style="left:${moveModel.startPos.toFixed(1)}%"></span>
            <span class="vxBbDot is-now" style="left:${moveModel.nowPos.toFixed(1)}%"></span>
            <span class="vxBbDot is-hi" style="left:92%"></span>
            <div class="vxBbNowTag" style="left:${moveModel.nowTagLeft.toFixed(1)}%">
              <small>Now</small> <span>${fmtCompactRank(moveModel.curRank)}</span>
              <span class="${isDrop ? 'arr-red' : 'arr-green'}">${nowArrowSvg}</span>
            </div>
            <div class="vxBbLoTag"><b>${safeEsc(moveModel.loLabel)}</b><small>${safeEsc(moveModel.loSub)}</small></div>
            <div class="vxBbStartTag" style="left:${moveModel.startTagLeft.toFixed(1)}%"><b>${fmtCompactRank(moveModel.prevRank)}</b><small>GW Start</small></div>
          </div>
        </div>`
      : `<div class="vxBbRailWrap"><div class="vxBbKpiSub" style="padding-top:20px">Rank ladder tiers loading…</div></div>`;

    const legCurCls = tone === 'green' ? 'is-cur-green' : tone === 'red' ? 'is-cur-red' : 'is-cur-neutral';

    const nextKey = JSON.stringify([
      mid,
      gw,
      subMode,
      tone,
      headline,
      rank,
      prevRank,
      activePoints,
      safetyDisplay,
      tplInfo.pct,
      capPlayer?.id,
      lineScores.capPts,
      lineScores.capStatus,
      top10kCap,
      mostCapPts,
      series.pts.length,
      moveModel.valid ? `${moveModel.loLabel}:${moveModel.hiLabel}:${moveModel.curRank}` : 'wait',
    ]);

    if (mount._vxKey === nextKey || (isPointerHoveringChart && mount.querySelector('#vxTestBbCard'))) {
      return;
    }
    mount._vxKey = nextKey;

    mount.innerHTML = `<section id="vxTestBbCard" class="is-${tone}" aria-label="Live gameweek rank tracker">
      <div class="vxBbHero">
        <div class="vxBbHeroLeft">
          <div class="vxBbStatusRow">
            <span class="vxBbBadgeIcon">${statusVectorSvg(tone)}</span>
            <h4 class="vxBbHeadline">${headlineArrow}<span>${safeEsc(headline)}</span></h4>
          </div>
          <div class="vxBbRankBlock">
            <div class="vxBbRankTop">
              <span class="vxBbRankKicker">LIVE RANK · GW ${gw}</span>
              <b class="vxBbRankNum">${fmtInt(rank)}</b>
            </div>
            <div class="vxBbRankDelta">${deltaHtml}</div>
          </div>
          <div class="vxBbSubSwitch" role="group" aria-label="Gameweek score mode">
            <button type="button" data-bb-sub="post" aria-pressed="${subMode === 'post'}">Post autosubs</button>
            <button type="button" data-bb-sub="pre" aria-pressed="${subMode === 'pre'}">Pre autosubs</button>
          </div>
        </div>
        <div class="vxBbHeroRight">
          <div class="vxBbChartHead">
            <span class="vxBbChartTitle">Rank this gameweek</span>
            <span class="vxBbLegend">
              <span class="vxBbLegItem"><i class="vxBbLegLine ${legCurCls}"></i>Current</span>
              <span class="vxBbLegItem"><i class="vxBbLegLine is-safe"></i>Safe</span>
            </span>
          </div>
          <div class="vxBbChartBox">
            ${chart.svg}
            <div class="vxBbChartTip" role="status" aria-live="polite"></div>
          </div>
          <div class="vxBbChartFoot"><span>GW Start</span><span>Now</span></div>
        </div>
      </div>

      <div class="vxBbKpiRow">
        <div class="vxBbKpiCell">
          <span class="vxBbKpiLabel">GAMEWEEK POINTS</span>
          <b class="vxBbKpiVal">${activePoints !== null ? activePoints : '—'}</b>
          <span class="vxBbKpiSub">${subMode === 'post' ? 'Post autosubs' : 'Pre autosubs'}${lineScores.hitCost ? ` · −${lineScores.hitCost} hit` : ''}</span>
        </div>
        <div class="vxBbKpiCell">
          <span class="vxBbKpiLabel">SAFETY SCORE</span>
          <button type="button" class="vxBbSafetyBtn" data-bb-safety aria-label="Inspect official safety calculation">
            <b class="vxBbKpiVal">${safeEsc(safetyDisplay)}</b>
          </button>
          <span class="vxBbKpiSub">${safeEsc(safetySub)}</span>
        </div>
        <div class="vxBbKpiCell">
          <span class="vxBbKpiLabel">${targetVectorSvg()}<span>TEMPLATE RATING</span></span>
          <b class="vxBbKpiVal">${tplInfo.pct !== null ? tplInfo.pct + '%' : '—'}</b>
          <span class="vxBbKpiSub">${safeEsc(tplInfo.label)}</span>
        </div>
      </div>

      <div class="vxBbBottomRow">
        <div class="vxBbCapCell">
          <span class="vxBbSectionTitle">CAPTAIN</span>
          <div class="vxBbCapHead">
            <div class="vxBbCapAvatar">
              ${capImgHtml}
              <span class="vxBbCapC" aria-label="Captain">C</span>
            </div>
            <div class="vxBbCapMeta">
              <div class="vxBbCapName">${safeEsc(capName)}</div>
              <div class="vxBbCapPts"><span>${safeEsc(capPtsStr)}</span><span class="vxBbCapStatus">${safeEsc(lineScores.capStatus)}</span></div>
            </div>
          </div>
          <div class="vxBbBars">
            ${barRow('You', lineScores.capPts, 'is-you')}
            ${barRow('Top 10K', top10kCap, 'is-top10k')}
            ${barRow('Most Cap', mostCapPts, 'is-most')}
          </div>
        </div>
        <div class="vxBbMoveCell">
          <span class="vxBbSectionTitle">RANK MOVEMENT</span>
          ${railHtml}
        </div>
      </div>
    </section>`;

    const card = mount.querySelector('#vxTestBbCard');
    if (!card) return;

    card.querySelectorAll('[data-bb-sub]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const nextMode = btn.dataset.bbSub;
        if (nextMode && nextMode !== subMode) {
          subMode = nextMode;
          mount._vxKey = '';
          renderTestBb();
        }
      });
    });

    const safetyBtn = card.querySelector('[data-bb-safety]');
    if (safetyBtn) {
      safetyBtn.addEventListener('click', () => {
        const liveBox = document.querySelector('#pitch .homeSquad .vxLiveTracker');
        if (liveBox && typeof vxSafetyDetails === 'function') {
          vxSafetyDetails(liveBox);
        }
      });
    }

    bindChartInteractions(card, chart);
  }

  window.vxRenderTestBb = renderTestBb;

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', scheduleRender, { once: true });
  } else {
    scheduleRender();
  }
})();
