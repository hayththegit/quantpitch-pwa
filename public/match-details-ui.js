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
    if (!g) return 'Buts : N/D';
    const m = g.m ?? g.played ?? g.n ?? 0;
    const gf = g.gf ?? g.scored ?? g.f ?? 0;
    const ga = g.ga ?? g.conceded ?? g.a ?? 0;
    if (!m) return 'Buts : N/D';
    return `Buts : ${gf} / ${ga} (${m} m. · ${(gf / m).toFixed(2)} / ${(ga / m).toFixed(2)})`;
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

  function renderDetails(m) {
    qpCurrentMatch = m;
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
        <div style="display:flex;justify-content:space-between;align-items:center;padding:4px 0;border-bottom:1px solid rgba(30,41,59,0.6);font-size:12px;">
          <span style="color:#94a3b8;">${dt}</span>
          <span style="color:#e2e8f0;font-weight:600;">${hn} ${sc} ${an}</span>
        </div>`;
      }).join('') : '<div style="font-size:12px;color:#64748b;padding:4px 0;">Aucun historique H2H</div>';
    } else {
      const list = qpHistTab === 'home' ? (d.home_recent || []) : (d.away_recent || []);
      rowsHtml = list.length ? list.map(x => {
        const sc = x.r === 'V' ? '#34d399' : (x.r === 'N' ? '#fbbf24' : '#f87171');
        return `
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:4px 0;border-bottom:1px solid rgba(30,41,59,0.6);font-size:12px;white-space:nowrap;">
          <div style="overflow:hidden;text-overflow:ellipsis;color:#cbd5e1;">
            <span style="color:#64748b;font-size:11px;">${(x.d || '').slice(5)}</span>
            <span style="display:inline-block;margin:0 4px;padding:0 4px;border-radius:3px;background:#1e293b;color:#94a3b8;font-size:10px;">${x.v}</span>
            <span>${x.opp}</span>
          </div>
          <span style="flex-shrink:0;font-weight:700;color:${sc};">${x.gf}-${x.ga} (${x.r})</span>
        </div>`;
      }).join('') : '<div style="font-size:12px;color:#64748b;padding:4px 0;">Aucun match récent</div>';
    }

    host.innerHTML = `
      <div class="card-header" style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:10px;">
        <span class="card-title">FORME, BUTS & HISTORIQUE</span>
        <div style="display:flex;gap:4px;">
          <button type="button" data-qp-split="global" style="${btnStyle(qpSplitMode === 'global')}">Global</button>
          <button type="button" data-qp-split="venue" style="${btnStyle(qpSplitMode === 'venue')}">Dom./Ext.</button>
        </div>
      </div>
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

    const pills = [{ day: '', label: `Toutes (${allOptions.length})` }].concat(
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
      renderDetails(loadedMatches[Number(e.target.value)]);
    }
  });

  const boot = setInterval(() => {
    const sel = document.getElementById('auto-match-select');
    if (sel && sel.options.length > 1) {
      clearInterval(boot);
      snapshotOptions();
      injectCalendarBar();
      if (typeof loadedMatches !== 'undefined') {
        renderDetails(loadedMatches[Number(sel.value)]);
      }
    }
  }, 250);
})();

setInterval(() => { try { if (typeof decorateMarkets === 'function') decorateMarkets(); } catch (e) {} }, 600);
