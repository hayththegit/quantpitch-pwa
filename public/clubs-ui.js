(function () {
  let intelData = null;
  let settleData = null;
  let activeView = 'clubs';
  let selectedHome = '';
  let selectedAway = '';
  let selectedLeague = '';
  let userSelectedMatch = false;
  let pageBootedAt = Date.now();
  let userInteracted = false;

  function normKey(s) {
    return String(s || '')
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .toLowerCase()
      .replace(/[^a-z0-9]/g, '');
  }

  function clearActiveMatchSelection() {
    selectedHome = '';
    selectedAway = '';
    selectedLeague = '';
    userSelectedMatch = false;
    renderClubsView();
  }

  function syncActiveMatchContext(matchObj) {
    if (!matchObj || (!matchObj.home && !matchObj.away)) {
      if (!userSelectedMatch) {
        renderClubsView();
        return;
      }
      clearActiveMatchSelection();
      return;
    }
    const isBootAutoSelect = !userInteracted && (Date.now() - pageBootedAt < 2500);
    if (isBootAutoSelect && !userSelectedMatch) {
      return;
    }
    selectedHome = matchObj.home || '';
    selectedAway = matchObj.away || '';
    selectedLeague = matchObj.league || '';
    userSelectedMatch = true;

    const lSel = document.getElementById('clubs-league-select');
    if (lSel && selectedLeague && [...lSel.options].some(o => o.value === selectedLeague)) {
      lSel.value = selectedLeague;
    }
    renderClubsView();
  }

  function matchSideRole(teamName) {
    if (!userSelectedMatch || (!selectedHome && !selectedAway)) return null;
    const k = normKey(teamName);
    if (!k) return null;
    const hk = normKey(selectedHome);
    const ak = normKey(selectedAway);
    if (hk && (k === hk || k.includes(hk) || hk.includes(k))) return 'home';
    if (ak && (k === ak || k.includes(ak) || ak.includes(k))) return 'away';
    return null;
  }

  function roleStyle(role) {
    if (role === 'home') {
      return {
        border: '1px solid rgba(52, 211, 153, 0.75)',
        bg: 'rgba(16, 185, 129, 0.14)',
        accent: '#34d399',
        tag: '<span style="margin-left:6px;padding:1px 5px;border-radius:4px;background:rgba(16,185,129,0.25);color:#34d399;font-size:9.5px;font-weight:800;">DOM · 1</span>'
      };
    }
    if (role === 'away') {
      return {
        border: '1px solid rgba(56, 189, 248, 0.75)',
        bg: 'rgba(56, 189, 248, 0.14)',
        accent: '#38bdf8',
        tag: '<span style="margin-left:6px;padding:1px 5px;border-radius:4px;background:rgba(56,189,248,0.25);color:#38bdf8;font-size:9.5px;font-weight:800;">EXT · 2</span>'
      };
    }
    return {
      border: '1px solid #1e293b',
      bg: '#0b1220',
      accent: '#f8fafc',
      tag: ''
    };
  }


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
      const allLeagueClubs = (intelData.clubs || []).filter(c => league === 'ALL' || c.league === league);
      const activeClubs = allLeagueClubs.filter(c => (Number(c.played) || 0) > 0);
      const zeroCount = allLeagueClubs.length - activeClubs.length;
      const showZero = Boolean(window.__qpShowZeroClubs);
      const clubs = showZero ? allLeagueClubs : activeClubs;
      if (!clubs.length && !zeroCount) {
        const standings = Array.isArray(lgObj.standings) ? lgObj.standings : [];
        const scorers = Array.isArray(lgObj.scorers) ? lgObj.scorers : [];
        let extraHtml = '';
        if (standings.length) {
          extraHtml += `<div class="section-title" style="margin-top:10px;">CLASSEMENT · ${league}</div>` +
            standings.slice(0, 10).map((r, i) => `<div class="market-row"><span><strong>${r.rank || (i+1)}. ${r.team || r.name || 'Club'}</strong></span><span>${r.pts ?? r.points ?? '—'} pts</span></div>`).join('');
        } else if (scorers.length) {
          extraHtml += `<div class="section-title" style="margin-top:10px;">BUTEURS · ${league}</div>` +
            scorers.slice(0, 8).map((s, i) => `<div class="market-row"><span><strong>${i+1}. ${s.player || s.name || 'Joueur'}</strong> <span class="helper-text">(${s.team || ''})</span></span><span>${s.goals ?? s.value ?? 0} buts</span></div>`).join('');
        }
        host.innerHTML = `<div class="card"><div class="section-title">${league}</div>` +
          `<div class="helper-text">Aucun match de <strong>${league}</strong> n'est au programme aujourd'hui (0 club actif sur le flux du jour).</div>${extraHtml}</div>`;
        return;
      }
      const toggleBtn = zeroCount > 0
        ? `<button type="button" id="qp-toggle-zero-clubs" style="padding:3px 8px;border-radius:6px;border:1px solid #334155;background:#0f172a;color:#cbd5e1;font-size:10.5px;font-weight:600;cursor:pointer;">${showZero ? 'Masquer 0 match (' + zeroCount + ')' : 'Voir 0 match (' + zeroCount + ')'}</button>`
        : '';
      const intro = `<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px;"><div class="helper-text" style="margin:0;">Classement par force <strong>Elo</strong> (clubs avec historique).</div>${toggleBtn}</div>` +
        (!clubs.length ? `<div class="helper-text" style="margin-bottom:8px;">Historique détaillé absent pour ce championnat (${zeroCount} club(s) en base Elo 1650). Consulte l'onglet <strong>Classement</strong> ci-dessus pour le tableau officiel ou clique sur <em>Voir 0 match</em>.</div>` : '');
      host.innerHTML = intro + clubs.map(c => {
        const st = roleStyle(matchSideRole(c.team));
        const playedNum = Number(c.played) || 0;
        const hasPlayed = playedNum > 0;
        const matchWord = playedNum === 1 ? 'match' : 'matchs';
        const eloLabel = hasPlayed ? `Elo ${c.elo}` : `Base Elo ${c.elo}`;
        const dynLabel = hasPlayed ? `Dyn. ${c.adj_ppm} pts/m` : 'Dyn. n/d';
        const goalsLabel = (hasPlayed || Number(c.gf_pg) > 0 || Number(c.ga_pg) > 0) ? `Marqués ${c.gf_pg}/m · Encaissés ${c.ga_pg}/m` : 'Stats n/d';
        const o25Label = hasPlayed ? `${c.over25_pct}%` : 'n/d';
        const bttsLabel = hasPlayed ? `${c.btts_pct}%` : 'n/d';
        return `
        <div style="background:${st.bg};border:${st.border};border-radius:10px;padding:10px;margin-bottom:8px;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
            <strong style="color:${st.accent};font-size:13px;">${c.team}${st.tag}</strong>
            <span style="font-size:11px;font-weight:800;color:${hasPlayed ? '#34d399' : '#94a3b8'};font-family:var(--mono);">${eloLabel}</span>
          </div>
          <div style="font-size:11px;color:#94a3b8;margin-bottom:6px;">${c.league} · ${playedNum} ${matchWord} · ${dynLabel}</div>
          <div style="display:flex;justify-content:space-between;align-items:center;font-size:11px;margin-bottom:6px;">
            <div style="display:flex;gap:3px;">${(c.form || []).map(badgeHtml).join('')}</div>
            <span style="color:#94a3b8;font-family:var(--mono);">${goalsLabel}</span>
          </div>
          <div style="display:flex;gap:10px;font-size:10.5px;color:#38bdf8;font-family:var(--mono);">
            <span>Over 2.5 : ${o25Label}</span>
            <span>BTTS : ${bttsLabel}</span>
          </div>
        </div>`;
      }).join('');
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
        ${rows.map(r => {
          const st = roleStyle(matchSideRole(r.team));
          const rowBg = st.tag ? `background:${st.bg};border-left:3px solid ${st.accent};border-radius:6px;padding:6px 6px;` : 'padding:6px 0;';
          return `
          <div style="font-size:12px;${rowBg}border-bottom:1px solid rgba(30,41,59,0.6);display:grid;grid-template-columns:28px 1fr 34px 38px 38px;align-items:center;">
            <span style="color:${st.tag ? st.accent : '#64748b'};font-weight:${st.tag ? '800' : '400'};font-family:var(--mono);">${r.rank}</span>
            <span style="color:${st.accent};font-weight:${st.tag ? '800' : '600'};white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${r.team}${st.tag}</span>
            <span style="text-align:right;color:#94a3b8;font-family:var(--mono);">${r.played}</span>
            <span style="text-align:right;color:${r.gd >= 0 ? '#34d399' : '#f87171'};font-family:var(--mono);">${r.gd >= 0 ? '+' : ''}${r.gd}</span>
            <span style="text-align:right;color:#f8fafc;font-weight:800;font-family:var(--mono);">${r.points}</span>
          </div>`;
        }).join('')}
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
      ${(() => {
        const wAll = Number(settleData.wins_all || 0);
        const tAll = Number(settleData.total_settled || 0);
        const pctAll = settleData.winrate_all ?? (tAll ? Math.round((wAll / tAll) * 100) : 0);
        const wLive = Number(settleData.wins_live || 0);
        const tLive = Number(settleData.live_settled || 0);
        const pctLive = settleData.winrate_live ?? (tLive ? Math.round((wLive / tLive) * 100) : 0);
        const liveCol = tLive === 0 ? '#94a3b8' : (pctLive > 0 ? '#34d399' : '#f87171');
        return `
      <div class="kpi-grid">
        <div class="kpi-box"><span>Signaux Soldés</span><strong>${wAll} gagnés / ${tAll} (${pctAll}%)</strong></div>
        <div class="kpi-box"><span>Winrate LIVE_PICK</span><strong style="color:${liveCol};">${pctLive}% (${wLive}/${tLive})</strong></div>
      </div>
      <div class="helper-text" style="margin-top:4px;margin-bottom:6px;font-size:10.5px;">Suivi automatique des signaux détectés (distinct de tes paris enregistrés ci-dessous).</div>`;
      })()}
      ${recent.length ? recent.map(r => `
        <div style="display:flex;justify-content:space-between;align-items:center;padding:5px 0;border-bottom:1px solid rgba(30,41,59,0.6);font-size:11.5px;">
          <span>${r.home} vs ${r.away} <strong style="color:#38bdf8;">[${r.market}]</strong></span>
          <span style="font-family:var(--mono);font-weight:800;color:${r.won ? '#34d399' : '#f87171'};">${r.score} ${r.won ? '✓' : '✗'}</span>
        </div>
      `).join('') : `<div class="helper-text">${settleData.total_tracked || 0} signaux en cours de suivi — règlement automatique dès la fin des matchs.</div>`}
    `;
  }

  async function initClubsAndSettle() {
    try {
      const r1 = await fetch('./data/teams_intel.json?t=' + Date.now());
      if (r1.ok) {
        intelData = await r1.json();
        const lSel = document.getElementById('clubs-league-select');
        if (lSel) {
          const ALL_LEAGUES = [
            'Premier League', 'La Liga', 'Bundesliga', 'Serie A', 'Ligue 1',
            'Eredivisie', 'Liga Portugal', 'Jupiler Pro League', 'Championship',
            'Scottish Premiership', 'Super Lig', 'Champions League', 'Europa League',
            'Brasileirao Serie A', 'Liga Profesional', 'MLS', 'Eliteserien', 'Allsvenskan'
          ];
          const leagues = Array.from(new Set([...ALL_LEAGUES, ...Object.keys(intelData.leagues || {})]));
          lSel.innerHTML = `<option value="ALL">Tous les championnats (${(intelData.clubs || []).length} clubs au programme)</option>` +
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
        syncActiveMatchContext(null);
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

  ['pointerdown', 'keydown', 'change'].forEach(ev => {
    window.addEventListener(ev, () => { userInteracted = true; }, { passive: true });
  });
  window.addEventListener('quantpitch:match-selected', (e) => {
    syncActiveMatchContext(e && e.detail ? e.detail : null);
  });
  window.addEventListener('DOMContentLoaded', () => {
    pageBootedAt = Date.now();
    bindTabSwitch();
    initClubsAndSettle();
    const mSel = document.getElementById('match-select');
    if (mSel) {
      mSel.addEventListener('change', () => {
        userInteracted = true;
        if (!mSel.value) {
          clearActiveMatchSelection();
          return;
        }
        const list = Array.isArray(window.loadedMatches) ? window.loadedMatches : [];
        const found = list.find(m => String(m.id) === String(mSel.value));
        if (found) syncActiveMatchContext(found);
      });
    }
  });
})();
