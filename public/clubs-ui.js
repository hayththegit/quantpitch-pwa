(function () {
  let intelData = null;
  let settleData = null;
  let activeView = 'clubs';

  function badgeHtml(res) {
    const bg = res === 'V' ? '#16a34a' : (res === 'N' ? '#d97706' : '#dc2626');
    return `<span style="display:inline-flex;align-items:center;justify-content:center;width:18px;height:18px;border-radius:4px;background:${bg};color:#fff;font-size:10px;font-weight:800;">${res}</span>`;
  }

  function renderClubsView() {
    const host = document.getElementById('clubs-content');
    const lSel = document.getElementById('clubs-league-select');
    if (!host || !lSel || !intelData) return;

    const league = lSel.value;
    const lgObj = (intelData.leagues || {})[league] || {};

    if (activeView === 'clubs') {
      const clubs = (intelData.clubs || []).filter(c => league === 'ALL' || c.league === league);
      if (!clubs.length) {
        host.innerHTML = '<div class="helper-text">Aucun club actif sur les matchs du jour pour cette ligue.</div>';
        return;
      }
      host.innerHTML = clubs.map(c => `
        <div style="background:#0b1220;border:1px solid #1e293b;border-radius:10px;padding:10px;margin-bottom:8px;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
            <strong style="color:#f8fafc;font-size:13px;">${c.team}</strong>
            <span style="font-size:11px;font-weight:800;color:#34d399;font-family:var(--mono);">Elo ${c.elo}</span>
          </div>
          <div style="font-size:11px;color:#94a3b8;margin-bottom:6px;">${c.league} · ${c.played} matchs · Dyn. ${c.adj_ppm} pts/m</div>
          <div style="display:flex;justify-content:space-between;align-items:center;font-size:11px;margin-bottom:6px;">
            <div style="display:flex;gap:3px;">${(c.form || []).map(badgeHtml).join('')}</div>
            <span style="color:#e2e8f0;font-family:var(--mono);">BP ${c.gf_pg} · BC ${c.ga_pg}</span>
          </div>
          <div style="display:flex;gap:10px;font-size:10.5px;color:#38bdf8;font-family:var(--mono);">
            <span>Over 2.5 : ${c.over25_pct}%</span>
            <span>BTTS : ${c.btts_pct}%</span>
          </div>
        </div>
      `).join('');
    } else if (activeView === 'standings') {
      const rows = lgObj.standings || [];
      if (!rows.length) {
        host.innerHTML = '<div class="helper-text">Sélectionne un championnat précis pour voir le classement.</div>';
        return;
      }
      host.innerHTML = `
        <div style="font-size:11px;color:#94a3b8;margin-bottom:6px;display:grid;grid-template-columns:28px 1fr 34px 38px 38px;font-weight:700;">
          <span>#</span><span>Club</span><span style="text-align:right;">MJ</span><span style="text-align:right;">Diff</span><span style="text-align:right;">Pts</span>
        </div>
        ${rows.map(r => `
          <div style="font-size:12px;padding:6px 0;border-bottom:1px solid rgba(30,41,59,0.6);display:grid;grid-template-columns:28px 1fr 34px 38px 38px;align-items:center;">
            <span style="color:#64748b;font-family:var(--mono);">${r.rank}</span>
            <span style="color:#f8fafc;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${r.team}</span>
            <span style="text-align:right;color:#94a3b8;font-family:var(--mono);">${r.played}</span>
            <span style="text-align:right;color:${r.gd >= 0 ? '#34d399' : '#f87171'};font-family:var(--mono);">${r.gd >= 0 ? '+' : ''}${r.gd}</span>
            <span style="text-align:right;color:#f8fafc;font-weight:800;font-family:var(--mono);">${r.points}</span>
          </div>
        `).join('')}
      `;
    } else if (activeView === 'leaders') {
      const sc = lgObj.top_scorers || [];
      const as = lgObj.top_assists || [];
      if (!sc.length && !as.length) {
        host.innerHTML = '<div class="helper-text">Sélectionne un championnat précis pour voir les buteurs et passeurs.</div>';
        return;
      }
      const renderList = (title, arr, unit) => `
        <div style="margin-bottom:12px;">
          <div style="font-size:11px;font-weight:800;color:#34d399;margin-bottom:6px;letter-spacing:.04em;">${title}</div>
          ${arr.map((p, i) => `
            <div style="display:flex;justify-content:space-between;align-items:center;padding:6px 0;border-bottom:1px solid rgba(30,41,59,0.6);font-size:12px;">
              <div>
                <span style="color:#64748b;font-family:var(--mono);margin-right:6px;">${i + 1}.</span>
                <strong style="color:#f8fafc;">${p.player}</strong>
                <span style="color:#94a3b8;font-size:11px;"> (${p.team})</span>
              </div>
              <span style="font-family:var(--mono);font-weight:800;color:#38bdf8;">${p.value} ${unit}</span>
            </div>
          `).join('')}
        </div>
      `;
      host.innerHTML = renderList('⚽ MEILLEURS BUTEURS', sc, 'buts') + renderList('🎯 MEILLEURS PASSEURS', as, 'passes');
    }
  }

  function renderSettlementCard() {
    const tabJ = document.getElementById('tab-journal');
    if (!tabJ || !settleData) return;
    let box = document.getElementById('qp-settlement-card');
    if (!box) {
      box = document.createElement('div');
      box.id = 'qp-settlement-card';
      box.className = 'card';
      tabJ.insertBefore(box, tabJ.firstChild);
    }
    const recent = (settleData.recent_settled || []).slice(0, 6);
    box.innerHTML = `
      <div class="card-header"><span class="card-title">⚖️ Bilan Auto des Signaux (ESPN)</span></div>
      <div class="kpi-grid">
        <div class="kpi-box"><span>Signaux Soldés</span><strong>${settleData.wins_all || 0} / ${settleData.total_settled || 0} (${settleData.winrate_all || 0}%)</strong></div>
        <div class="kpi-box"><span>Winrate LIVE_PICK</span><strong style="color:#34d399;">${settleData.winrate_live || 0}% (${settleData.wins_live || 0}/${settleData.live_settled || 0})</strong></div>
      </div>
      ${recent.length ? recent.map(r => `
        <div style="display:flex;justify-content:space-between;align-items:center;padding:5px 0;border-bottom:1px solid rgba(30,41,59,0.6);font-size:11.5px;">
          <span>${r.home} vs ${r.away} <strong style="color:#38bdf8;">[${r.market}]</strong></span>
          <span style="font-family:var(--mono);font-weight:800;color:${r.won ? '#34d399' : '#f87171'};">${r.score} ${r.won ? '✓' : '✗'}</span>
        </div>
      `).join('') : '<div class="helper-text">${settleData.total_tracked || 0} signaux en cours de suivi — règlement automatique dès la fin des matchs.</div>'}
    `;
  }

  async function initClubsAndSettle() {
    try {
      const r1 = await fetch('./data/teams_intel.json?t=' + Date.now());
      if (r1.ok) {
        intelData = await r1.json();
        const lSel = document.getElementById('clubs-league-select');
        if (lSel) {
          const leagues = Object.keys(intelData.leagues || {});
          lSel.innerHTML = `<option value="ALL">Tous les championnats (${(intelData.clubs || []).length} clubs actifs)</option>` +
            leagues.map(l => `<option value="${l}">${l}</option>`).join('');
          lSel.onchange = renderClubsView;
        }
        document.querySelectorAll('#clubs-subtabs button').forEach(btn => {
          btn.onclick = () => {
            activeView = btn.dataset.cview;
            document.querySelectorAll('#clubs-subtabs button').forEach(b => {
              b.className = b === btn ? 'btn btn-primary' : 'btn btn-secondary';
            });
            renderClubsView();
          };
        });
        renderClubsView();
      }
    } catch (e) {}

    try {
      const r2 = await fetch('./data/settlement.json?t=' + Date.now());
      if (r2.ok) {
        settleData = await r2.json();
        renderSettlementCard();
      }
    } catch (e) {}
  }

  
  function bindTabSwitch() {
    document.querySelectorAll('.nav-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        const target = btn.getAttribute('data-target');
        if (!target) return;
        document.querySelectorAll('.nav-btn').forEach(b => b.classList.toggle('active', b === btn));
        document.querySelectorAll('.tab-panel, main > section').forEach(sec => {
          sec.style.display = (sec.id === target) ? 'block' : 'none';
        });
        if (target === 'tab-clubs' && !intelData) {
          initClubsAndSettle();
        }
      });
    });
  }

  window.addEventListener('DOMContentLoaded', () => { bindTabSwitch(); initClubsAndSettle(); });
})();
