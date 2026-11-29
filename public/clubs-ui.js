(function () {
  let intelData = null;
  let signalHistoryData = { items: {} };
  let trackedSignalKeys = loadTrackedSignalKeys();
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
      const clubs = (intelData.clubs || [])
        .filter(c => league === 'ALL' || c.league === league)
        .sort((a, b) => (Number(b.elo) || 0) - (Number(a.elo) || 0) ||
          String(a.team || '').localeCompare(String(b.team || ''), 'fr'));
      if (!clubs.length) {
        host.innerHTML = `<div class="card"><div class="section-title">${league === 'ALL' ? 'Clubs' : league}</div><div class="helper-text">Aucun classement de clubs disponible pour cette sélection.</div></div>`;
        return;
      }
      const intro = `<div class="helper-text" style="margin-bottom:8px;">${clubs.length} club(s) classé(s) par <strong>Elo décroissant</strong>, indépendamment du calendrier des matchs.</div>`;
      host.innerHTML = intro + clubs.map(c => {
        const st = roleStyle(matchSideRole(c.team));
        const playedNum = Number(c.played) || 0;
        const tablePlayed = Number(c.table_played) || 0;
        const hasHistory = c.has_history === true || (c.has_history == null && playedNum > 0);
        const historyLabel = hasHistory
          ? playedNum + ' matchs avec statistiques détaillées'
          : tablePlayed > 0
            ? 'Classement : ' + tablePlayed + ' matchs · forme détaillée indisponible'
            : 'Statistiques de forme indisponibles';
        const eloRating = Number.isFinite(Number(c.elo)) ? Number(c.elo) : 1650;
        const eloSourceLabel = c.elo_source === 'clubelo'
          ? 'ClubElo'
          : c.elo_source === 'csv_history'
            ? 'archives de résultats'
            : 'provisoire';
        const eloLabel = 'Elo ' + eloRating.toFixed(0) + ' · ' + eloSourceLabel;
        const dynLabel = hasHistory && Number.isFinite(Number(c.adj_ppm)) ? `Dyn. ${Number(c.adj_ppm).toFixed(2)} pts/m` : 'Dyn. n/d';
        const goalsLabel = hasHistory && Number.isFinite(Number(c.gf_pg)) && Number.isFinite(Number(c.ga_pg)) ? `Marqués ${Number(c.gf_pg).toFixed(2)}/m · Encaissés ${Number(c.ga_pg).toFixed(2)}/m` : 'Stats n/d';
        const o25Label = hasHistory && Number.isFinite(Number(c.over25_pct)) ? `${c.over25_pct}%` : 'n/d';
        const bttsLabel = hasHistory && Number.isFinite(Number(c.btts_pct)) ? `${c.btts_pct}%` : 'n/d';
        return `
        <div style="background:${st.bg};border:${st.border};border-radius:10px;padding:10px;margin-bottom:8px;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
            <strong style="color:${st.accent};font-size:13px;">${c.team}${st.tag}</strong>
            <span style="font-size:11px;font-weight:800;color:${hasHistory ? '#34d399' : '#94a3b8'};font-family:var(--mono);">${eloLabel}</span>
          </div>
          <div style="font-size:11px;color:#94a3b8;margin-bottom:6px;">${c.league} · ${historyLabel} · ${dynLabel}</div>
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

  function loadTrackedSignalKeys() {
    try {
      const saved = JSON.parse(localStorage.getItem('qp_tracked_signals_v1') || '[]');
      return new Set(Array.isArray(saved) ? saved.map(String) : []);
    } catch (_) {
      return new Set();
    }
  }

  function saveTrackedSignalKeys() {
    try {
      localStorage.setItem('qp_tracked_signals_v1', JSON.stringify(Array.from(trackedSignalKeys)));
    } catch (_) {}
  }

  function toggleTrackedSignal(key) {
    const signalKey = String(key);
    if (trackedSignalKeys.has(signalKey)) trackedSignalKeys.delete(signalKey);
    else trackedSignalKeys.add(signalKey);
    saveTrackedSignalKeys();
    renderSettlementCard();
  }

  function renderSettlementCard() {
    const tabJ = document.getElementById('tab-journal');
    if (!tabJ) return;
    let box = document.getElementById('qp-settlement-card');
    if (!box) {
      box = document.createElement('div');
      box.id = 'qp-settlement-card';
      box.className = 'card';
      tabJ.insertBefore(box, tabJ.firstChild);
      box.addEventListener('click', (event) => {
        const button = event.target.closest('[data-signal-toggle]');
        if (!button) return;
        toggleTrackedSignal(decodeURIComponent(button.dataset.signalKey || ''));
      });
    }

    const entries = Object.entries((signalHistoryData && signalHistoryData.items) || {})
      .sort((a, b) => String(b[1].day || '').localeCompare(String(a[1].day || '')));
    const tracked = entries.filter(([key]) => trackedSignalKeys.has(String(key)));
    const settled = tracked.filter(([, item]) => item.settled);
    const wins = settled.filter(([, item]) => item.won === true).length;
    const accuracy = settled.length ? (100 * wins / settled.length).toFixed(1) : '—';
    const signalRows = entries.filter(([key], index) => index < 40 || trackedSignalKeys.has(String(key))).map(([key, item]) => {
      const isTracked = trackedSignalKeys.has(String(key));
      const state = item.settled
        ? ((item.score || 'Terminé') + ' · ' + (item.won === true ? 'prédiction correcte' : 'prédiction incorrecte'))
        : 'Résultat en attente';
      const signalKey = encodeURIComponent(String(key));
      return '<div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:7px 0;border-bottom:1px solid rgba(30,41,59,0.6);font-size:11.5px;">' +
        '<div style="min-width:0;"><strong>' + (item.home || 'Domicile') + ' – ' + (item.away || 'Extérieur') + '</strong>' +
        '<div class="helper-text">' + (item.day || '') + ' · ' + (item.league || '') + ' · ' + (item.market || 'Signal') +
        ' · ' + state + '</div></div>' +
        '<button type="button" data-signal-toggle data-signal-key="' + signalKey + '" style="flex:none;padding:4px 8px;border-radius:6px;border:1px solid #334155;background:#0f172a;color:#cbd5e1;font-size:10.5px;cursor:pointer;">' +
        (isTracked ? 'Retirer' : 'Ajouter') + '</button></div>';
    }).join('');

    box.innerHTML = '<div class="card-header"><span class="card-title">Suivi de simulation des signaux</span></div>' +
      '<div class="kpi-grid">' +
      '<div class="kpi-box"><span>Signaux suivis sur cet appareil</span><strong>' + tracked.length + '</strong></div>' +
      '<div class="kpi-box"><span>Résultats connus · précision</span><strong>' + settled.length + ' · ' + accuracy + (accuracy === '—' ? '' : '%') + ' (' + wins + '/' + settled.length + ')</strong></div>' +
      '</div>' +
      '<div class="helper-text" style="margin:5px 0 8px;">Ajoute ou retire les signaux de test. Cette sélection est enregistrée dans ce navigateur et sert uniquement à mesurer les prédictions du modèle.</div>' +
      (signalRows || '<div class="helper-text">Aucun signal détecté dans l’historique disponible.</div>');
  }

  async function initClubsAndSettle() {
    try {
      const r1 = await fetch('./data/teams_intel.json');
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
          lSel.innerHTML = `<option value="ALL">Tous les championnats (${(intelData.clubs || []).length} clubs classés)</option>` +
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
      const r2 = await fetch('./data/picks_history.json', { cache: 'no-cache' });
      if (r2.ok) {
        signalHistoryData = await r2.json();
        if (!signalHistoryData || typeof signalHistoryData.items !== 'object') signalHistoryData = { items: {} };
        renderSettlementCard();
      }
    } catch (e) {
      renderSettlementCard();
    }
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
