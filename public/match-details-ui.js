(function () {
  const badge = (r) => {
    const c = r === 'W' ? '#16a34a' : r === 'D' ? '#d97706' : '#dc2626';
    const l = r === 'W' ? 'V' : r === 'D' ? 'N' : 'D';
    return `<span style="display:inline-block;width:20px;height:20px;line-height:20px;text-align:center;border-radius:4px;background:${c};color:#fff;font-size:11px;font-weight:700;margin-right:3px;">${l}</span>`;
  };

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
    const hf = (d.home_form || []).map(badge).join('') || '<span style="opacity:.6">N/D</span>';
    const af = (d.away_form || []).map(badge).join('') || '<span style="opacity:.6">N/D</span>';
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
    if (e.target && e.target.id === 'auto-match-select' && typeof loadedMatches !== 'undefined') {
      renderDetails(loadedMatches[Number(e.target.value)]);
    }
  });
  setInterval(() => {
    const sel = document.getElementById('auto-match-select');
    if (sel && sel.value !== '' && typeof loadedMatches !== 'undefined' && !document.getElementById('match-details-card')) {
      renderDetails(loadedMatches[Number(sel.value)]);
    }
  }, 800);
})();
