(function () {
  let selectedDate = '';

  const badge = (r) => {
    const c = r === 'W' ? '#16a34a' : r === 'D' ? '#d97706' : '#dc2626';
    const l = r === 'W' ? 'V' : r === 'D' ? 'N' : 'D';
    return `<span style="display:inline-block;width:20px;height:20px;line-height:20px;text-align:center;border-radius:4px;background:${c};color:#fff;font-size:11px;font-weight:700;margin-right:3px;">${l}</span>`;
  };

  function dayKey(m) {
    return (m.kickoff_utc || m.kickoff || '').slice(0, 10);
  }

  function formatDayLabel(isoDay) {
    const today = new Date().toISOString().slice(0, 10);
    const tomorrow = new Date(Date.now() + 86400000).toISOString().slice(0, 10);
    if (isoDay === today) return "Aujourd'hui";
    if (isoDay === tomorrow) return 'Demain';
    const [y, mo, d] = isoDay.split('-');
    return d && mo ? `${d}/${mo}` : isoDay;
  }

  function applyDateFilter() {
    const sel = document.getElementById('auto-match-select');
    const lgSel = document.getElementById('league-filter-select');
    if (!sel || typeof loadedMatches === 'undefined' || !loadedMatches.length) return;

    const league = lgSel ? lgSel.value : 'ALL';
    const prevVal = sel.value;
    sel.innerHTML = '';

    loadedMatches.forEach((m, idx) => {
      if (league !== 'ALL' && m.league !== league) return;
      if (selectedDate && dayKey(m) !== selectedDate) return;
      const opt = document.createElement('option');
      opt.value = String(idx);
      const hm = (m.kickoff_utc || m.kickoff || '').slice(11, 16);
      opt.textContent = `${hm ? hm + ' · ' : ''}${m.home} vs ${m.away}`;
      sel.appendChild(opt);
    });

    if (sel.options.length > 0) {
      const keep = [...sel.options].some(o => o.value === prevVal);
      sel.value = keep ? prevVal : sel.options[0].value;
      sel.dispatchEvent(new Event('change'));
    } else {
      renderDetails(null);
    }
  }

  function buildDateBar() {
    const sel = document.getElementById('auto-match-select');
    const card = sel?.closest('.card');
    if (!card || typeof loadedMatches === 'undefined' || !loadedMatches.length) return;

    const counts = {};
    loadedMatches.forEach(m => {
      const d = dayKey(m);
      if (d) counts[d] = (counts[d] || 0) + 1;
    });
    const days = Object.keys(counts).sort();
    if (!days.length) return;
    if (!selectedDate) {
      const today = new Date().toISOString().slice(0, 10);
      selectedDate = counts[today] ? today : days[0];
    }

    let bar = document.getElementById('qp-date-bar');
    if (!bar) {
      bar = document.createElement('div');
      bar.id = 'qp-date-bar';
      bar.style.cssText = 'display:flex;gap:6px;overflow-x:auto;padding-bottom:8px;margin-bottom:8px;scrollbar-width:none;';
      const grid = sel.closest('.grid-2') || sel.parentElement;
      card.insertBefore(bar, grid);
    }

    const items = [{ key: '', label: `Tous (${loadedMatches.length})` }].concat(
      days.slice(0, 14).map(d => ({ key: d, label: `${formatDayLabel(d)} (${counts[d]})` }))
    );

    bar.innerHTML = items.map(it => {
      const active = selectedDate === it.key;
      return `<button type="button" data-day="${it.key}" style="flex:0 0 auto;padding:6px 10px;border-radius:999px;border:1px solid ${active ? '#22c55e' : 'rgba(255,255,255,.15)'};background:${active ? 'rgba(34,197,94,.2)' : 'rgba(255,255,255,.04)'};color:${active ? '#4ade80' : '#e2e8f0'};font-size:12px;font-weight:600;cursor:pointer;">${it.label}</button>`;
    }).join('');

    bar.querySelectorAll('button').forEach(btn => {
      btn.onclick = () => {
        selectedDate = btn.dataset.day;
        buildDateBar();
        applyDateFilter();
      };
    });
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
    if (!m) { box.style.display = 'none'; return; }
    box.style.display = 'block';
    const d = m.details || {};
    const hg = d.home_goals || { played: 0, scored: 0, conceded: 0 };
    const ag = d.away_goals || { played: 0, scored: 0, conceded: 0 };
    const hf = (d.home_form && d.home_form.length) ? d.home_form.map(badge).join('') : '<span style="opacity:.6">N/D</span>';
    const af = (d.away_form && d.away_form.length) ? d.away_form.map(badge).join('') : '<span style="opacity:.6">N/D</span>';
    const h2hHtml = (d.h2h && d.h2h.length)
      ? d.h2h.map(x => `<div style="display:flex;justify-content:space-between;padding:4px 0;border-bottom:1px solid rgba(255,255,255,.07);font-size:12px;"><span>${x.date}</span><span>${x.home} <b>${x.score}</b> ${x.away}</span></div>`).join('')
      : '<div style="font-size:12px;opacity:.7;">Aucune confrontation récente trouvée dans l’historique CSV.</div>';

    box.innerHTML = `
      <div class="card-header"><span class="card-title">Forme, Buts & H2H</span><span class="badge badge-neutral">CSV Hist.</span></div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:10px;font-size:13px;">
        <div><b>${m.home}</b><div style="margin:4px 0;">${hf}</div><div style="font-size:12px;opacity:.85;">Buts : <b>${hg.scored}</b> marqués / <b>${hg.conceded}</b> encaissés (${hg.played} m.)</div></div>
        <div><b>${m.away}</b><div style="margin:4px 0;">${af}</div><div style="font-size:12px;opacity:.85;">Buts : <b>${ag.scored}</b> marqués / <b>${ag.conceded}</b> encaissés (${ag.played} m.)</div></div>
      </div>
      <div style="font-size:12px;font-weight:600;margin-bottom:4px;">5 dernières confrontations (H2H)</div>
      ${h2hHtml}`;
  }

  document.addEventListener('change', (e) => {
    if (!e.target || typeof loadedMatches === 'undefined') return;
    if (e.target.id === 'league-filter-select') {
      setTimeout(applyDateFilter, 10);
    } else if (e.target.id === 'auto-match-select') {
      renderDetails(loadedMatches[Number(e.target.value)]);
    }
  });

  const boot = setInterval(() => {
    if (typeof loadedMatches !== 'undefined' && loadedMatches.length > 0 && document.getElementById('auto-match-select')) {
      clearInterval(boot);
      buildDateBar();
      applyDateFilter();
    }
  }, 300);
})();
