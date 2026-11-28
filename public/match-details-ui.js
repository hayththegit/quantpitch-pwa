(function () {
  let allOptions = [];
  let selectedDay = '';

  const badge = (r) => {
    const c = r === 'W' ? '#16a34a' : r === 'D' ? '#d97706' : '#dc2626';
    const l = r === 'W' ? 'V' : r === 'D' ? 'N' : 'D';
    return `<span style="display:inline-block;width:20px;height:20px;line-height:20px;text-align:center;border-radius:4px;background:${c};color:#fff;font-size:11px;font-weight:700;margin-right:3px;">${l}</span>`;
  };

  function extractDay(text) {
    const m = (text || "").match(/(\d{2})-(\d{2})/);
    if (!m) return "";
    return `${Number(m[1]) < 8 ? "2027" : "2026"}-${m[1]}-${m[2]}`;
  }
  let qpCurrentMatch = null;
  let qpSplitMode = 'global';
  let qpHistTab = 'h2h';

  function qpShort(name) {
    return (name || '').replace(/^(FC|CF|RC|Real|Sporting|Atletico|AS|AC|US|OGC|OSC|AJ|Stade|Olympique)\s+/i, '').replace(/^Rayo\s+/i, '').slice(0, 14);
  }

  function qpNormRes(r) {
    if (r === 'W' || r === 'V') return 'V';
    if (r === 'D' || r === 'N') return 'N';
    return 'D';
  }

  function qpBadge(r) {
    const code = qpNormRes(r);
    const bg = code === 'V' ? '#10b981' : (code === 'N' ? '#f59e0b' : '#ef4444');
    return `<span style="display:inline-flex;align-items:center;justify-content:center;width:20px;height:20px;border-radius:4px;background:${bg};color:#0b1120;font-weight:800;font-size:11px;">${code}</span>`;
  }

  function qpTrendsText(t) {
    if (!t || !t.n) return 'Tendances: N/D';
    return `O2.5: ${t.over25}/${t.n} · BTTS: ${t.btts}/${t.n}`;
  }

  function qpGoalsText(g) {
    if (!g) return '<span style="color:#64748b;">Aucune donnée de buts</span>';
    const m = Number(g.played ?? g.m ?? 0);
    const gf = Number(g.scored ?? g.gf ?? 0);
    const ga = Number(g.conceded ?? g.ga ?? 0);
    if (!m) return '<span style="color:#64748b;">0 match enregistré</span>';
    const avgF = (gf / m).toFixed(2);
    const avgA = (ga / m).toFixed(2);
    return `
      <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:4px;">
        <span style="padding:2px 6px;border-radius:5px;background:rgba(16,185,129,0.12);color:#34d399;font-weight:700;font-size:11px;">Marqués : ${avgF}/m</span>
        <span style="padding:2px 6px;border-radius:5px;background:rgba(248,113,113,0.12);color:#fca5a5;font-weight:700;font-size:11px;">Encaissés : ${avgA}/m</span>
      </div>
      <div style="font-size:10px;color:#94a3b8;">Archive (${m} matchs) : ${gf} marqués · ${ga} encaissés</div>`;
  }

  function decorateMarkets() {
    if (!qpCurrentMatch || !qpCurrentMatch.details) return;
    const d = qpCurrentMatch.details;
    const ht = qpSplitMode === 'venue' && d.home_split ? d.home_split.trends : d.home_trends;
    const at = qpSplitMode === 'venue' && d.away_split ? d.away_split.trends : d.away_trends;
    if (!ht || !at || !ht.n || !at.n) return;

    const root = document.body;
    root.querySelectorAll('*').forEach(labelEl => {
      if (labelEl.children.length > 0 && !labelEl.querySelector('.qp-real-badge')) return;
      const ownTxt = Array.from(labelEl.childNodes).filter(n => n.nodeType === 3).map(n => n.textContent).join('');
      const isO25 = ownTxt.includes('Over 2.5 Buts');
      const isBtts = ownTxt.includes('BTTS Oui (GG)');
      if (!isO25 && !isBtts) return;
      const row = labelEl.parentElement || labelEl;
      const txt = row.textContent || '';

      const hVal = isO25 ? ht.over25 : ht.btts;
      const aVal = isO25 ? at.over25 : at.btts;
      const realRate = (hVal + aVal) / (ht.n + at.n);
      const pm = txt.match(/(\d+(?:\.\d+)?)\s*%/);
      const modelProb = pm ? parseFloat(pm[1]) : 50;

      let bg = 'rgba(148,163,184,0.14)', fg = '#94a3b8';
      if ((modelProb >= 55 && realRate >= 0.6) || (modelProb < 45 && realRate <= 0.4)) {
        bg = 'rgba(16,185,129,0.16)'; fg = '#34d399';
      } else if ((modelProb >= 55 && realRate <= 0.4) || (modelProb < 45 && realRate >= 0.6)) {
        bg = 'rgba(245,158,11,0.16)'; fg = '#fbbf24';
      }

      let badge = labelEl.querySelector('.qp-real-badge');
      if (!badge) {
        badge = document.createElement('span');
        badge.className = 'qp-real-badge';
        labelEl.appendChild(badge);
      }
      badge.style.cssText = `display:inline-block;margin-left:6px;padding:1px 6px;border-radius:999px;font-size:10px;font-weight:700;background:${bg};color:${fg};vertical-align:middle;`;
      const nextTxt = `Réel: ${hVal}/${ht.n} · ${aVal}/${at.n}`;
      if (badge.textContent !== nextTxt) badge.textContent = nextTxt;
    });
  }

  let qpSignalsOpen = true;

  function qpDcScan(m) {
    const lh = m.league_home || 1.45, la = m.league_away || 1.15;
    const lH = Math.max(0.15, ((m.home_xg || lh) * (m.away_xga || la)) / lh);
    const lA = Math.max(0.15, ((m.away_xg || la) * (m.home_xga || lh)) / la);
    const rho = (m.details && m.details.intel && typeof m.details.intel.league_rho === 'number') ? m.details.intel.league_rho : -0.08;
    const fact = [1, 1, 2, 6, 24, 120, 720];
    const pH = fact.map((f, k) => Math.exp(-lH) * Math.pow(lH, k) / f);
    const pA = fact.map((f, k) => Math.exp(-lA) * Math.pow(lA, k) / f);
    let tot = 0, p1 = 0, p2 = 0, po25 = 0, pbtts = 0;
    const g = [];
    for (let x = 0; x < 7; x++) {
      g[x] = [];
      for (let y = 0; y < 7; y++) {
        let tau = 1;
        if (x === 0 && y === 0) tau = 1 - lH * lA * rho;
        else if (x === 1 && y === 0) tau = 1 + lA * rho;
        else if (x === 0 && y === 1) tau = 1 + lH * rho;
        else if (x === 1 && y === 1) tau = 1 - rho;
        const v = Math.max(0, pH[x] * pA[y] * tau);
        g[x][y] = v; tot += v;
      }
    }
    for (let x = 0; x < 7; x++) for (let y = 0; y < 7; y++) {
      const p = g[x][y] / (tot || 1);
      if (x > y) p1 += p; else if (y > x) p2 += p;
      if (x + y > 2) po25 += p;
      if (x > 0 && y > 0) pbtts += p;
    }
    return { p1, p2, po25, pu25: 1 - po25, pbtts };
  }

  function qpSelectMatch(idx) {
    const selects = document.querySelectorAll('select');
    const sel = document.getElementById('matchSelect') || selects[1];
    if (!sel) return;
    if (!Array.from(sel.options).some(o => Number(o.value) === idx) && selects[0]) {
      selects[0].selectedIndex = 0;
      selects[0].dispatchEvent(new Event('change', { bubbles: true }));
    }
    sel.value = String(idx);
    sel.dispatchEvent(new Event('change', { bubbles: true }));
    const card = document.getElementById('qp-match-details');
    if (card) card.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  function renderTopSignals(cur) {
    if (typeof loadedMatches === 'undefined' || !Array.isArray(loadedMatches) || !loadedMatches.length) return;
    const dInp = document.querySelector('input[type="date"]');
    const day = (cur && (cur.kickoff_utc || cur.kickoff) || (dInp && dInp.value) || '').slice(0, 10);
    if (!day) return;
    const host = document.getElementById('qp-top-signals') || (() => {
      const c = document.createElement('div');
      c.id = 'qp-top-signals';
      c.className = 'card';
      c.style.marginBottom = '14px';
      const det = document.getElementById('qp-match-details');
      if (det && det.parentNode) det.parentNode.insertBefore(c, det);
      return c;
    })();
    if (!host) return;

    const picks = [];
    loadedMatches.forEach((m, idx) => {
      if ((m.kickoff_utc || m.kickoff || '').slice(0, 10) !== day) return;
      if (m.details && m.details.pick && m.details.pick.pick_status === 'BLOCKED_PICK') return;
      const st = qpDcScan(m);
      const d = m.details || {}, it = d.intel || {};
      const conf = it.confidence || 50, ed = it.elo_diff || 0;
      const ht = (d.home_split && d.home_split.trends) || d.home_trends || {};
      const at = (d.away_split && d.away_split.trends) || d.away_trends || {};
      const tn = (ht.n || 0) + (at.n || 0);
      const rO25 = tn ? ((ht.over25 || 0) + (at.over25 || 0)) / tn : 0.5;
      const rBtts = tn ? ((ht.btts || 0) + (at.btts || 0)) / tn : 0.5;
      const cands = [];
      if (st.p1 >= 0.56) cands.push({ mkt: '1 (' + qpShort(m.home) + ')', p: st.p1, sc: st.p1 * 100 + conf * 0.25 + Math.max(0, ed / 15), tag: ed > 0 ? 'Elo +' + ed : '' });
      if (st.p2 >= 0.54) cands.push({ mkt: '2 (' + qpShort(m.away) + ')', p: st.p2, sc: st.p2 * 100 + conf * 0.25 + Math.max(0, -ed / 15), tag: ed < 0 ? 'Elo +' + (-ed) : '' });
      if (st.po25 >= 0.60) cands.push({ mkt: 'Over 2.5', p: st.po25, sc: st.po25 * 100 + conf * 0.25 + rO25 * 16, tag: tn ? 'Réel ' + ((ht.over25||0)+(at.over25||0)) + '/' + tn : '' });
      if (st.pu25 >= 0.58) cands.push({ mkt: 'Under 2.5', p: st.pu25, sc: st.pu25 * 100 + conf * 0.25 + (1 - rO25) * 16, tag: tn ? 'Réel ' + (tn - (ht.over25||0) - (at.over25||0)) + '/' + tn : '' });
      if (st.pbtts >= 0.60) cands.push({ mkt: 'BTTS Oui', p: st.pbtts, sc: st.pbtts * 100 + conf * 0.25 + rBtts * 16, tag: tn ? 'Réel ' + ((ht.btts||0)+(at.btts||0)) + '/' + tn : '' });
      cands.sort((a, b) => b.sc - a.sc);
      if (cands[0]) { const dupKey = (m.kickoff || m.kickoff_utc || '').slice(11, 16) + '|' + (m.home || '').slice(0, 8).toLowerCase();
      if (!picks.some(p => ((p.m.kickoff || p.m.kickoff_utc || '').slice(11, 16) + '|' + (p.m.home || '').slice(0, 8).toLowerCase()) === dupKey)) {
        picks.push({ idx, m, best: cands[0], conf });
      }
      }
    });

    const seen = new Set();
    const uniq = [];
    picks.sort((a, b) => b.best.sc - a.best.sc);
    for (const item of picks) {
      const m = item.m;
      const k = ((m.kickoff || m.kickoff_utc || '').slice(11, 16)) + '|' +
        (m.home || '').toLowerCase().replace(/[^a-z0-9]/g, '').slice(0, 7) + '|' +
        (m.away || '').toLowerCase().replace(/[^a-z0-9]/g, '').slice(0, 7);
      if (seen.has(k)) continue;
      seen.add(k);
      uniq.push(item);
    }
    const mktCnt = {}, top = [];
    for (const item of uniq) {
      const cat = item.best.mkt.startsWith('Over') || item.best.mkt.startsWith('Under') ? 'OU' : (item.best.mkt.startsWith('BTTS') ? 'BTTS' : '1X2');
      if ((mktCnt[cat] || 0) >= 3) continue;
      mktCnt[cat] = (mktCnt[cat] || 0) + 1;
      top.push(item);
      if (top.length >= 6) break;
    }
    if (!top.length) { host.style.display = 'none'; return; }
    host.style.display = '';
    const dLab = day.slice(8, 10) + '/' + day.slice(5, 7);

    host.innerHTML = `
      <div class="card-header" style="display:flex;justify-content:space-between;align-items:center;margin-bottom:${qpSignalsOpen ? '8px' : '0'};">
        <span class="card-title">TOP SIGNAUX DU JOUR · ${dLab} (${top.length})</span>
        <button type="button" id="qp-sig-toggle" style="padding:3px 8px;border-radius:6px;border:1px solid #1e293b;background:#0f172a;color:#94a3b8;font-size:11px;font-weight:600;cursor:pointer;">${qpSignalsOpen ? 'Masquer' : 'Afficher'}</button>
      </div>
      ${qpSignalsOpen ? `<div style="font-size:10px;color:#64748b;margin-bottom:6px;">Clique sur un signal pour charger le match · <span style="color:#94a3b8;">Conf.</span> = fiabilité /100 · <span style="color:#94a3b8;">Réel</span> = fréquence récente</div>` + top.map(({ idx, m, best, conf }) => {
        const pct = (best.p * 100).toFixed(0);
        const odd = (1 / best.p).toFixed(2);
        const tm = (m.kickoff || m.kickoff_utc || '').slice(11, 16);
        return `<div data-qp-idx="${idx}" style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:8px 8px;margin-bottom:4px;border-radius:8px;background:rgba(15,23,42,0.55);border:1px solid rgba(30,41,59,0.75);cursor:pointer;">
          <div style="min-width:0;">
            <div style="font-size:10px;color:#64748b;">${tm} · ${m.league || ''}</div>
            <div style="font-size:12px;font-weight:700;color:#f8fafc;line-height:1.3;">${m.home} vs ${m.away}</div>
          </div>
          <div style="flex-shrink:0;text-align:right;">
            <div style="display:inline-block;padding:2px 7px;border-radius:999px;background:rgba(16,185,129,0.16);color:#34d399;font-size:11px;font-weight:800;">${best.mkt} · ${pct}% <span style="color:#94a3b8;font-weight:600;">@${odd}</span></div>
            <div style="font-size:10px;color:#94a3b8;margin-top:2px;">${best.tag ? best.tag + ' · ' : ''}Conf. ${conf}</div>
          </div>
        </div>`;
      }).join('') : ''}`;

    const tgl = document.getElementById('qp-sig-toggle');
    if (tgl) tgl.onclick = () => { qpSignalsOpen = !qpSignalsOpen; renderTopSignals(qpCurrentMatch); };
    host.querySelectorAll('[data-qp-idx]').forEach(el => {
      el.onclick = () => {
        qpSelectMatch(Number(el.dataset.qpIdx));
        const topCard = document.querySelector('.card');
        if (topCard) topCard.scrollIntoView({ behavior: 'smooth', block: 'start' });
      };
    });
  }

  let qpHelpOpen = false;

  let qpHasExplicitMatch = false;
  window.addEventListener('quantpitch:manual-run', (ev) => {
    qpHasExplicitMatch = false;
    qpCurrentMatch = null;
    const d = (ev && ev.detail) || {};
    const host = document.getElementById('qp-match-details-card');
    if (host) {
      host.innerHTML = `<div class="card-header"><span class="card-title">FORME, BUTS & HISTORIQUE</span></div><div class="qp-empty-state">Analyse manuelle (${d.home || 'Domicile'} vs ${d.away || 'Extérieur'}) — sélectionne un match du calendrier pour afficher l'historique complet et la forme.</div>`;
    }
  });
  window.addEventListener('quantpitch:match-selected', () => {
    qpHasExplicitMatch = true;
  });
  window.addEventListener('quantpitch:match-cleared', () => {
    qpHasExplicitMatch = false;
    qpCurrentMatch = null;
    const host = document.getElementById('qp-match-details-card');
    if (host) host.innerHTML = `<div class="card-header"><span class="card-title">FORME, BUTS & HISTORIQUE</span></div><div class="qp-empty-state">Aucun match sélectionné. Choisis un match pour afficher la lecture, la forme et l'historique.</div>`;
  });

  function qpBuildStory(m, d) {
    const it = d.intel || {};
    const st = qpDcScan(m);
    const diff = it.elo_diff || 0;
    const hN = qpShort(m.home), aN = qpShort(m.away);
    let force = `Match équilibré sur le papier entre ${hN} et ${aN}`;
    if (diff >= 90) force = `${hN} part net favori à domicile (écart Elo +${diff})`;
    else if (diff >= 35) force = `Léger avantage pour ${hN} à domicile (+${diff} Elo)`;
    else if (diff <= -90) force = `${aN} supérieur sur le papier malgré le déplacement (+${-diff} Elo)`;
    else if (diff <= -35) force = `Léger avantage visiteur pour ${aN} (+${-diff} Elo)`;

    const totG = ((st.lh != null && st.la != null) ? (st.lh + st.la) : ((m.home_xg || 1.4) + (m.away_xg || 1.2))).toFixed(1);
    let pace = `Rythme modéré (${totG} buts attendus)`;
    if (st.po25 >= 0.65) pace = `Rencontre annoncée ouverte (${totG} buts attendus, Over 2.5 à ${(st.po25 * 100).toFixed(0)}%)`;
    else if (st.pu25 >= 0.62) pace = `Match fermé attendu (${totG} buts estimés, Under 2.5 à ${(st.pu25 * 100).toFixed(0)}%)`;
    if (st.pbtts >= 0.65) pace += ` avec deux attaques capables de marquer (BTTS ${(st.pbtts * 100).toFixed(0)}%)`;

    const c = it.confidence ?? 50;
    const risk = c >= 72
      ? `Fiabilité élevée (${c}/100) : scores récents réguliers.`
      : (c >= 52
        ? `Fiabilité modérée (${c}/100) : privilégier une mise standard.`
        : `Fiabilité volatile (${c}/100) : résultats récents irréguliers, réduire la mise.`);

    return `${force}. ${pace}. ${risk}`;
  }

  function qpDynTag(ppm) {
    if (typeof ppm !== 'number') return '-';
    if (ppm >= 1.85) return `En forme (${ppm})`;
    if (ppm >= 1.35) return `Solide (${ppm})`;
    return `En peine (${ppm})`;
  }

  function qpSyncRho(m) {
    const r = m && m.details && m.details.intel && m.details.intel.league_rho;
    if (typeof r !== 'number' || Number.isNaN(r)) return;
    if (typeof settings !== 'undefined' && settings.rho !== r) {
      settings.rho = r;
      const inp = document.getElementById('set-rho');
      if (inp) inp.value = r;
      if (typeof runAnalysis === 'function') runAnalysis();
    }
  }

  function qpSyncRho(m) {
    const r = m && m.details && m.details.intel && m.details.intel.league_rho;
    if (typeof r !== 'number' || Number.isNaN(r)) return;
    if (typeof settings !== 'undefined' && settings.rho !== r) {
      settings.rho = r;
      const inp = document.getElementById('set-rho');
      if (inp) inp.value = r;
      if (typeof runAnalysis === 'function') runAnalysis();
    }
  }

  function renderDetails(m) {
    qpCurrentMatch = m;
    qpSyncRho(m);
    qpSyncRho(m);
    setTimeout(() => renderTopSignals(m), 20);
    const host = document.getElementById('qp-match-details') || (() => {
      const c = document.createElement('div');
      c.id = 'qp-match-details';
      c.className = 'card';
      c.style.marginBottom = '14px';
      const selRef = document.getElementById('matchSelect') || document.querySelectorAll('select')[1];
      const anchor = (selRef && selRef.closest('.card')) || document.querySelector('.card');
      if (anchor && anchor.parentNode) anchor.parentNode.insertBefore(c, anchor.nextSibling);
      return c;
      const mo = new MutationObserver(() => decorateMarkets());
  if (document.body) mo.observe(document.body, { childList: true, subtree: true });
})();
    if (!host) return;
    if (!m || !m.details) { host.style.display = 'none'; return; }
    host.style.display = '';
    const d = m.details;

    const useSplit = qpSplitMode === 'venue' && d.home_split && d.away_split;
    const hForm = useSplit ? d.home_split.form : (d.home_form || []);
    const aForm = useSplit ? d.away_split.form : (d.away_form || []);
    const hGoals = useSplit ? d.home_split.goals : d.home_goals;
    const aGoals = useSplit ? d.away_split.goals : d.away_goals;
    const hTrends = useSplit ? d.home_split.trends : d.home_trends;
    const aTrends = useSplit ? d.away_split.trends : d.away_trends;

    const btnStyle = (active) => active
      ? 'padding:3px 8px;border-radius:6px;border:1px solid #10b981;background:rgba(16,185,129,0.16);color:#34d399;font-size:11px;font-weight:700;cursor:pointer;'
      : 'padding:3px 8px;border-radius:6px;border:1px solid #1e293b;background:transparent;color:#94a3b8;font-size:11px;font-weight:600;cursor:pointer;';

    const tabStyle = (active) => active
      ? 'flex:1;padding:5px 4px;border-radius:6px;border:1px solid #10b981;background:rgba(16,185,129,0.14);color:#e2e8f0;font-size:11px;font-weight:700;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;'
      : 'flex:1;padding:5px 4px;border-radius:6px;border:1px solid #1e293b;background:#0f172a;color:#94a3b8;font-size:11px;font-weight:600;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;';

    let rowsHtml = '';
    if (qpHistTab === 'h2h') {
      const h2h = d.h2h || [];
      rowsHtml = h2h.length ? h2h.map(x => {
        const dt = x.d || x.date || '';
        const hn = x.h || x.home || x.t1 || x.HomeTeam || '';
        const an = x.a || x.away || x.t2 || x.AwayTeam || '';
        const sc = (x.score ?? x.s ?? x.res) != null ? (x.score ?? x.s ?? x.res) : `${x.hg ?? x.fthg ?? '?'}-${x.ag ?? x.ftag ?? '?'}`;
        return `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:6px 8px;margin-bottom:4px;border-radius:7px;background:#0b1220;border:1px solid #1e293b;font-size:11.5px;">
          <span style="color:#64748b;font-family:var(--mono);font-size:10.5px;flex-shrink:0;">${dt}</span>
          <span style="color:#e2e8f0;font-weight:600;text-align:right;overflow:hidden;text-overflow:ellipsis;">${hn} <strong style="color:#38bdf8;font-family:var(--mono);padding:0 4px;">${sc}</strong> ${an}</span>
        </div>`;
      }).join('') : '<div style="font-size:12px;color:#64748b;padding:6px 0;">Aucune confrontation directe récente dans l\'archive.</div>';
    } else {
      const list = qpHistTab === 'home' ? (d.home_recent || []) : (d.away_recent || []);
      const venueTitle = qpHistTab === 'home'
        ? (qpSplitMode === 'venue' ? `Derniers matchs à DOMICILE de ${m.home}` : `Derniers matchs (toutes compétitions) de ${m.home}`)
        : (qpSplitMode === 'venue' ? `Derniers matchs à l'EXTÉRIEUR de ${m.away}` : `Derniers matchs (toutes compétitions) de ${m.away}`);
      const subHeader = `<div style="font-size:10.5px;color:#94a3b8;margin-bottom:6px;font-weight:600;">${venueTitle}</div>`;
      rowsHtml = list.length ? subHeader + list.map(x => {
        const sc = x.r === 'V' ? '#34d399' : (x.r === 'N' ? '#fbbf24' : '#f87171');
        const bg = x.r === 'V' ? 'rgba(16,185,129,0.14)' : (x.r === 'N' ? 'rgba(251,191,36,0.14)' : 'rgba(248,113,113,0.14)');
        const lieu = x.v === 'D' || x.v === 'H' ? 'DOM' : 'EXT';
        return `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:6px 8px;margin-bottom:4px;border-radius:7px;background:#0b1220;border:1px solid #1e293b;font-size:11.5px;">
          <div style="display:flex;align-items:center;gap:6px;min-width:0;">
            <span style="display:inline-flex;align-items:center;justify-content:center;width:18px;height:18px;border-radius:4px;background:${bg};color:${sc};font-weight:800;font-size:10px;flex-shrink:0;">${x.r}</span>
            <span style="padding:1px 4px;border-radius:4px;background:#1e293b;color:#94a3b8;font-size:9.5px;font-weight:700;flex-shrink:0;">${lieu}</span>
            <span style="color:#e2e8f0;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">vs ${x.opp}</span>
          </div>
          <div style="display:flex;align-items:center;gap:8px;flex-shrink:0;">
            <span style="font-family:var(--mono);font-weight:800;color:${sc};">${x.gf}-${x.ga}</span>
            <span style="color:#64748b;font-family:var(--mono);font-size:10px;">${(x.d || '').slice(5)}</span>
          </div>
        </div>`;
      }).join('') : '<div style="font-size:12px;color:#64748b;padding:6px 0;">Aucun match récent sur ce filtre.</div>';
    }

    if (!qpHasExplicitMatch || !m) {
      host.innerHTML = `<div class="card-header"><span class="card-title">FORME, BUTS & HISTORIQUE</span></div><div class="qp-empty-state">Aucun match sélectionné. Choisis un match pour afficher la lecture, la forme et l\'historique.</div>`;
      return;
    }
    host.innerHTML = `
      <div class="card-header" style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:10px;">
        <span class="card-title">FORME, BUTS & HISTORIQUE</span>
        <div style="display:flex;gap:4px;">
          <button type="button" data-qp-split="global" style="${btnStyle(qpSplitMode === 'global')}">Global</button>
          <button type="button" data-qp-split="venue" style="${btnStyle(qpSplitMode === 'venue')}">Dom./Ext.</button>
        </div>
      </div>
      ${(() => {
        const it = d.intel || {};
        if (!it.home_elo) return '';
        const diff = it.elo_diff || 0;
        const dCol = diff > 25 ? '#34d399' : (diff < -25 ? '#f87171' : '#94a3b8');
        const cVal = it.confidence ?? 50;
        const cCol = cVal >= 72 ? '#34d399' : (cVal >= 52 ? '#fbbf24' : '#f87171');
        const cHint = cVal >= 72 ? 'Régulier' : (cVal >= 52 ? 'Correct' : 'Irrégulier');
        const story = qpBuildStory(m, d);
        return `<div style="margin-bottom:10px;padding:9px 10px;border-radius:8px;background:rgba(16,185,129,0.08);border:1px solid rgba(16,185,129,0.28);">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
            <span style="font-size:10px;font-weight:800;letter-spacing:.04em;color:#34d399;">LECTURE DU MATCH</span>
            <button type="button" id="qp-help-btn" style="padding:1px 7px;border-radius:999px;border:1px solid #334155;background:#0f172a;color:#cbd5e1;font-size:10px;font-weight:700;cursor:pointer;">${qpHelpOpen ? 'Fermer l’aide' : '? Comprendre'}</button>
          </div>
          <div style="font-size:11.5px;line-height:1.45;color:#e2e8f0;">${story}</div>
          ${qpHelpOpen ? `<div style="margin-top:8px;padding-top:7px;border-top:1px dashed #334155;font-size:10.5px;line-height:1.45;color:#94a3b8;">
            <div><strong style="color:#f8fafc;">• Force (Elo) :</strong> mesure le niveau réel du club. +100 pts = net avantage.</div>
            <div><strong style="color:#f8fafc;">• Dynamique (5 m.) :</strong> indice pondéré par le niveau des adversaires (distinct des buts sur 5 matchs).</div>
            <div><strong style="color:#f8fafc;">• Fiabilité :</strong> régularité des scores récents. Sous 50, évite les grosses mises.</div>
            <div><strong style="color:#f8fafc;">• λ (Buts attendus) :</strong> moyenne de buts estimée par le modèle Poisson / Dixon-Coles.</div>
          </div>` : ''}
        </div>
        <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-bottom:10px;padding:7px 8px;border-radius:8px;background:#0b1220;border:1px solid #1e293b;font-size:11px;">
          <div><div style="color:#64748b;font-size:9.5px;">FORCE (ELO)</div><div style="color:#f8fafc;font-weight:700;">${it.home_elo} · ${it.away_elo} <span style="color:${dCol};">(${diff >= 0 ? '+' : ''}${diff})</span></div></div>
          <div><div style="color:#64748b;font-size:9.5px;">DYNAMIQUE (5 M.)</div><div style="color:#e2e8f0;font-weight:700;font-size:10.5px;">${qpDynTag(it.home_adj_ppm)}</div><div style="color:#94a3b8;font-size:10px;">vs ${qpDynTag(it.away_adj_ppm)}</div></div>
          <div style="text-align:right;"><div style="color:#64748b;font-size:9.5px;">FIABILITÉ</div><div style="color:${cCol};font-weight:800;">${cVal}/100</div><div style="color:${cCol};font-size:10px;">${cHint}</div></div>
        </div>`;
      })()}
      ${useSplit ? '<div style="margin-bottom:8px;padding:5px 8px;border-radius:6px;background:rgba(56,189,248,0.1);border:1px solid rgba(56,189,248,0.28);color:#7dd3fc;font-size:10.5px;">Mode <strong>Dom./Ext.</strong> : stats de <strong>' + m.home + ' à domicile</strong> vs <strong>' + m.away + ' à l\'extérieur</strong>.</div>' : ''}
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:12px;">
        <div>
          <div style="font-weight:700;color:#f8fafc;font-size:13px;margin-bottom:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">
            ${m.home} ${useSplit ? '<span style="font-size:10px;color:#34d399;">(DOM)</span>' : ''}
          </div>
          <div style="display:flex;gap:4px;margin-bottom:6px;">${hForm.map(qpBadge).join('') || '<span style="color:#64748b;font-size:12px;">N/D</span>'}</div>
          <div style="font-size:11px;color:#cbd5e1;line-height:1.35;">${qpGoalsText(hGoals)}</div>
          <div style="font-size:11px;color:#60a5fa;margin-top:3px;font-weight:600;">${qpTrendsText(hTrends)}</div>
        </div>
        <div>
          <div style="font-weight:700;color:#f8fafc;font-size:13px;margin-bottom:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">
            ${m.away} ${useSplit ? '<span style="font-size:10px;color:#34d399;">(EXT)</span>' : ''}
          </div>
          <div style="display:flex;gap:4px;margin-bottom:6px;">${aForm.map(qpBadge).join('') || '<span style="color:#64748b;font-size:12px;">N/D</span>'}</div>
          <div style="font-size:11px;color:#cbd5e1;line-height:1.35;">${qpGoalsText(aGoals)}</div>
          <div style="font-size:11px;color:#60a5fa;margin-top:3px;font-weight:600;">${qpTrendsText(aTrends)}</div>
        </div>
      </div>
      <div style="display:flex;gap:6px;margin-bottom:8px;">
        <button type="button" data-qp-tab="h2h" style="${tabStyle(qpHistTab === 'h2h')}">H2H (${(d.h2h || []).length})</button>
        <button type="button" data-qp-tab="home" style="${tabStyle(qpHistTab === 'home')}">${qpShort(m.home)} (5)</button>
        <button type="button" data-qp-tab="away" style="${tabStyle(qpHistTab === 'away')}">${qpShort(m.away)} (5)</button>
      </div>
      <div>${rowsHtml}</div>
    `;

    host.querySelectorAll('[data-qp-split]').forEach(b => {
      b.onclick = () => { qpSplitMode = b.dataset.qpSplit; renderDetails(qpCurrentMatch); };
    });
    host.querySelectorAll('[data-qp-tab]').forEach(b => {
      b.onclick = () => { qpHistTab = b.dataset.qpTab; renderDetails(qpCurrentMatch); };
    });
    setTimeout(decorateMarkets, 30);
  }
  function snapshotOptions() {
    const sel = document.getElementById('auto-match-select');
    if (!sel) return;
    allOptions = [...sel.options].map(o => ({
      value: o.value,
      text: o.textContent,
      day: extractDay(o.textContent)
    }));
  }

  function filterByDay() {
    const sel = document.getElementById('auto-match-select');
    if (!sel || !allOptions.length) return;
    const prev = sel.value;
    if (!selectedDay && sel.options.length === allOptions.length) return;
    sel.innerHTML = '';
    const filtered = selectedDay ? allOptions.filter(o => o.day === selectedDay) : allOptions;
    filtered.forEach(o => {
      const opt = document.createElement('option');
      opt.value = o.value;
      opt.textContent = o.text;
      sel.appendChild(opt);
    });
    if (sel.options.length > 0) {
      sel.value = [...sel.options].some(o => o.value === prev) ? prev : sel.options[0].value;
      sel.dispatchEvent(new Event('change'));
    }
  }

  function injectCalendarBar() {
    const sel = document.getElementById('auto-match-select');
    const card = sel?.closest('.card');
    if (!card || !allOptions.length) return;

    const counts = {};
    allOptions.forEach(o => { if (o.day) counts[o.day] = (counts[o.day] || 0) + 1; });
    const days = Object.keys(counts).sort();

    let wrap = document.getElementById('qp-calendar-wrap');
    if (!wrap) {
      wrap = document.createElement('div');
      wrap.id = 'qp-calendar-wrap';
      wrap.style.cssText = 'margin:8px 0 10px 0;';
      const header = card.querySelector('.card-header') || card.firstElementChild;
      header.insertAdjacentElement('afterend', wrap);
    }

    const realMatchesCount = Math.max(0, allOptions.length - 1);
    const pills = [{ day: '', label: `Toutes (${realMatchesCount})` }].concat(
      days.slice(0, 10).map(d => ({ day: d, label: `${d.slice(8, 10)}/${d.slice(5, 7)} (${counts[d]})` }))
    );

    wrap.innerHTML = `
      <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px;">
        <span style="font-size:12px;opacity:.8;white-space:nowrap;">📅 Date :</span>
        <input type="date" id="qp-date-picker" value="${selectedDay}" style="flex:1;padding:6px 10px;border-radius:8px;border:1px solid rgba(255,255,255,.18);background:#0f172a;color:#f8fafc;font-size:13px;">
        ${selectedDay ? '<button type="button" id="qp-date-clear" style="padding:6px 10px;border-radius:8px;border:1px solid rgba(255,255,255,.18);background:rgba(255,255,255,.06);color:#f8fafc;font-size:12px;">Tout</button>' : ''}
      </div>
      <div style="display:flex;gap:6px;overflow-x:auto;padding-bottom:4px;scrollbar-width:none;">
        ${pills.map(p => {
          const act = selectedDay === p.day;
          return `<button type="button" class="qp-day-pill" data-day="${p.day}" style="flex:0 0 auto;padding:5px 10px;border-radius:999px;border:1px solid ${act ? '#22c55e' : 'rgba(255,255,255,.16)'};background:${act ? 'rgba(34,197,94,.22)' : 'rgba(255,255,255,.04)'};color:${act ? '#4ade80' : '#e2e8f0'};font-size:12px;font-weight:600;cursor:pointer;">${p.label}</button>`;
        }).join('')}
      </div>`;

    const picker = document.getElementById('qp-date-picker');
    if (picker) {
      picker.onchange = () => { selectedDay = picker.value; injectCalendarBar(); filterByDay(); };
    }
    const clr = document.getElementById('qp-date-clear');
    if (clr) {
      clr.onclick = () => { selectedDay = ''; injectCalendarBar(); filterByDay(); };
    }
    wrap.querySelectorAll('.qp-day-pill').forEach(b => {
      b.onclick = () => { selectedDay = b.dataset.day; injectCalendarBar(); filterByDay(); };
    });
  }

  document.addEventListener('change', (e) => {
    if (!e.target) return;
    if (e.target.id === 'league-filter-select') {
      setTimeout(() => { snapshotOptions(); injectCalendarBar(); filterByDay(); }, 30);
    } else if (e.target.id === 'auto-match-select' && typeof loadedMatches !== 'undefined') {
      if (e.target.value === '') {
        qpHasExplicitMatch = false;
        qpCurrentMatch = null;
        const host = document.getElementById('qp-match-details-card');
        if (host) host.innerHTML = `<div class="card-header"><span class="card-title">FORME, BUTS & HISTORIQUE</span></div><div class="qp-empty-state">Aucun match sélectionné. Choisis un match pour afficher la lecture, la forme et l'historique.</div>`;
      } else {
        qpHasExplicitMatch = true;
        renderDetails(loadedMatches[Number(e.target.value)]);
      }
    }
  });

  const boot = setInterval(() => {
    const sel = document.getElementById('auto-match-select');
    if (sel && sel.options.length > 1) {
      clearInterval(boot);
      snapshotOptions();
      injectCalendarBar();
      if (qpHasExplicitMatch && sel.value !== '' && typeof loadedMatches !== 'undefined') {
        renderDetails(loadedMatches[Number(sel.value)]);
      } else {
        const host = document.getElementById('qp-match-details-card');
        if (host) host.innerHTML = `<div class="card-header"><span class="card-title">FORME, BUTS & HISTORIQUE</span></div><div class="qp-empty-state">Aucun match sélectionné. Choisis un match pour afficher la lecture, la forme et l'historique.</div>`;
      }
    }
  }, 250);
})();

setInterval(() => { try { if (typeof decorateMarkets === 'function') decorateMarkets(); } catch (e) {} }, 600);
