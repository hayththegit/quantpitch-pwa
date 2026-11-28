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
  })-(\d{2})/);
    if (!m) return '';
    const yr = Number(m[1]) < 8 ? '2027' : '2026';
    return `${yr}-${m[1]}-${m[2]}`;
  }

  function renderDetails(m) {
    let box = document.getElementById('match-details-card');
    if (!box) {
      const target = document.getElementById('auto-match-select')?.closest('.card');
      if (!target) return;
      box = document.createElement('div');
      box.id = 'match-details-card';
      box.className = 'card';
      target.insertAdjacentElement('afterend', box);
    }
    if (!m || !m.details) { box.style.display = 'none'; return; }
    box.style.display = 'block';
    const d = m.details;
    const hg = d.home_goals || { played: 0, scored: 0, conceded: 0 };
    const ag = d.away_goals || { played: 0, scored: 0, conceded: 0 };
    const ht = d.home_trends || { n: 0, over25: 0, btts: 0 };
    const at = d.away_trends || { n: 0, over25: 0, btts: 0 };
    const avg = (g) => g.played ? `${(g.scored/g.played).toFixed(2)} / ${(g.conceded/g.played).toFixed(2)} par m.` : "N/D";
    const tr = (t) => t.n ? `O2.5: <b>${t.over25}/${t.n}</b> · BTTS: <b>${t.btts}/${t.n}</b>` : "Tendances: N/D";
    const hf = (d.home_form || []).map(badge).join('') || '<span style="opacity:.6">N/D</span>';
    const af = (d.away_form || []).map(badge).join('') || '<span style="opacity:.6">N/D</span>';
    const h2hHtml = (d.h2h && d.h2h.length)
      ? d.h2h.map(x => `<div style="display:flex;justify-content:space-between;padding:4px 0;border-bottom:1px solid rgba(255,255,255,.07);font-size:12px;"><span>${x.date}</span><span>${x.home} <b>${x.score}</b> ${x.away}</span></div>`).join('')
      : '<div style="font-size:12px;opacity:.7;">Aucune confrontation récente trouvée dans l’historique CSV.</div>';

    box.innerHTML = `
      <div class="card-header"><span class="card-title">FORME, BUTS & H2H</span><span class="badge badge-neutral">CSV Hist.</span></div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:10px;font-size:13px;">
        <div><b>${m.home}</b><div style="margin:4px 0;">${hf}</div><div style="font-size:12px;opacity:.85;">Buts : <b>${hg.scored}</b> marqués / <b>${hg.conceded}</b> encaissés (${hg.played} m. · ${avg(hg)})</div><div style="font-size:11px;color:#93c5fd;margin-top:2px;">${tr(ht)}</div></div>
        <div><b>${m.away}</b><div style="margin:4px 0;">${af}</div><div style="font-size:12px;opacity:.85;">Buts : <b>${ag.scored}</b> marqués / <b>${ag.conceded}</b> encaissés (${ag.played} m. · ${avg(ag)})</div><div style="font-size:11px;color:#93c5fd;margin-top:2px;">${tr(at)}</div></div>
      </div>
      <div style="font-size:12px;font-weight:600;margin-bottom:4px;">5 dernières confrontations (H2H)</div>
      ${h2hHtml}`;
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
