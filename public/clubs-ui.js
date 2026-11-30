(function () {
  let intelData = null;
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

  function historicalNumber(value) {
    if (value === null || value === undefined || value === '') return null;
    const number = Number(value);
    return Number.isFinite(number) && number >= 0 ? number : null;
  }

  function historicalMedian(values) {
    const sorted = values.filter(Number.isFinite).sort((a, b) => a - b);
    if (!sorted.length) return null;
    const middle = Math.floor(sorted.length / 2);
    return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
  }

  function historyEscape(value) {
    return String(value ?? '').replace(/[&<>"']/g, character => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    })[character]);
  }

  function renderHistoricalView(league) {
    const host = document.getElementById('clubs-content');
    if (!host || !intelData) return;
    const allProfiles = Array.isArray(intelData.clubs) ? intelData.clubs : [];
    const profiles = allProfiles.filter(club => league === 'ALL' || club.league === league);
    const withHistory = profiles.filter(club =>
      club.has_history === true &&
      historicalNumber(club.played) !== null &&
      historicalNumber(club.played) > 0
    );
    const withoutHistory = profiles.length - withHistory.length;
    const gfValues = withHistory.map(club => historicalNumber(club.gf_pg)).filter(value => value !== null);
    const gaValues = withHistory.map(club => historicalNumber(club.ga_pg)).filter(value => value !== null);
    const medianGf = historicalMedian(gfValues);
    const medianGa = historicalMedian(gaValues);
    const formatRate = value => value === null ? 'N/D' : value.toFixed(2);
    const updatedAt = typeof intelData.updated_at === 'string' ? new Date(intelData.updated_at) : null;
    const updatedLabel = updatedAt && Number.isFinite(updatedAt.getTime())
      ? updatedAt.toLocaleString('fr-FR', { timeZone: 'UTC', dateStyle: 'medium', timeStyle: 'short' }) + ' UTC'
      : 'N/D';
    const schemaLabel = Number.isInteger(intelData.schema_version)
      ? 'v' + intelData.schema_version
      : 'non renseigné';
    const provenance = intelData.data_provenance && typeof intelData.data_provenance === 'object'
      ? intelData.data_provenance
      : null;
    const qualitySummary = intelData.quality_summary && typeof intelData.quality_summary === 'object'
      ? intelData.quality_summary
      : null;
    const provenanceRows = provenance
      ? Object.entries(provenance).map(([key, value]) =>
          `<div>${historyEscape(key.replace(/_/g, ' '))} : ${historyEscape(value)}</div>`).join('')
      : '';
    const qualityRows = qualitySummary
      ? [
          ['Profils clubs', qualitySummary.clubs_total],
          ['Profils avec Elo', qualitySummary.clubs_with_elo],
          ['Profils sans Elo', qualitySummary.clubs_without_elo],
          ['Compétitions avec classement', qualitySummary.leagues_with_standings]
        ].filter(([, value]) => historicalNumber(value) !== null)
          .map(([label, value]) => `<div>${historyEscape(label)} : ${historicalNumber(value)}</div>`).join('')
      : '';
    const coverage = profiles.length ? Math.round((withHistory.length / profiles.length) * 100) : 0;

    const renderRows = (title, rows, metricKey, description) => {
      const validRows = rows
        .filter(club => historicalNumber(club[metricKey]) !== null)
        .sort((a, b) => metricKey === 'ga_pg'
          ? historicalNumber(a[metricKey]) - historicalNumber(b[metricKey])
          : historicalNumber(b[metricKey]) - historicalNumber(a[metricKey]))
        .slice(0, 5);
      if (!validRows.length) {
        return `<div class="helper-text">Aucune valeur historique exploitable pour cette sélection.</div>`;
      }
      return `
        <div class="history-list">
          <div class="history-list-title">${title}</div>
          <div class="helper-text">${description}</div>
          ${validRows.map((club, index) => `
            <div class="history-row">
              <span class="history-rank">${index + 1}</span>
              <span class="history-team">${historyEscape(club.team)}</span>
              <span class="history-sample">${historicalNumber(club.played) ?? 'N/D'} matchs</span>
              <strong class="history-rate">${formatRate(historicalNumber(club[metricKey]))}</strong>
            </div>
          `).join('')}
        </div>`;
    };

    host.innerHTML = `
      <section class="history-panel">
        <div class="history-panel-heading">Couverture historique</div>
        <div class="history-kpis">
          <div class="history-kpi"><strong>${withHistory.length}</strong><span>profils avec historique</span></div>
          <div class="history-kpi"><strong>${withoutHistory}</strong><span>profils sans historique</span></div>
          <div class="history-kpi"><strong>${coverage}%</strong><span>couverture des profils</span></div>
        </div>
        <div class="history-progress" role="img" aria-label="Couverture historique : ${coverage} pour cent">
          <span style="width:${coverage}%"></span>
        </div>
        <div class="history-panel-heading">Médianes historiques par club</div>
        <div class="history-kpis history-kpis-two">
          <div class="history-kpi"><strong>${formatRate(medianGf)}</strong><span>buts marqués / match</span></div>
          <div class="history-kpi"><strong>${formatRate(medianGa)}</strong><span>buts encaissés / match</span></div>
        </div>
        <p class="helper-text">Médianes non pondérées calculées uniquement sur les profils avec une valeur disponible. Elles décrivent le snapshot historique, pas la saison en cours.</p>
      </section>
      ${renderRows('Buts marqués par match — valeurs les plus élevées', withHistory, 'gf_pg', 'Moyennes historiques observées dans les profils clubs.')}
      ${renderRows('Buts encaissés par match — valeurs les plus faibles', withHistory, 'ga_pg', 'Valeurs historiques les plus faibles parmi les profils disponibles.')}
      <section class="history-note">
        <strong>Traçabilité du snapshot</strong>
        <div>Dernière mise à jour déclarée : ${historyEscape(updatedLabel)}</div>
        <div>Version du schéma : ${historyEscape(schemaLabel)}</div>
        <div>Provenance des données : ${provenance ? 'documentée' : 'absente du snapshot actuel'}</div>
        <div>Résumé qualité : ${qualitySummary ? 'disponible' : 'absent du snapshot actuel'}</div>
        ${provenanceRows}
        ${qualityRows}
        <p class="helper-text">${provenance || qualitySummary
          ? 'La date ou la saison exacte de référence reste à confirmer si elle n’est pas explicitement indiquée dans les métadonnées.'
          : 'La période exacte et la provenance détaillée ne sont pas incluses dans le snapshot chargé. Ne pas attribuer ces moyennes à la saison actuelle.'}</p>
      </section>
    `;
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
        const hasElo = c.elo !== null && c.elo !== undefined && c.elo !== '' && Number.isFinite(Number(c.elo));
        const eloRating = hasElo ? Number(c.elo) : null;
        const eloSourceLabel = c.elo_source === 'clubelo'
          ? 'ClubElo'
          : c.elo_source === 'csv_history_estimate'
            ? 'estimation historique CSV'
            : 'indisponible';
        const eloLabel = hasElo ? 'Elo ' + eloRating.toFixed(0) + ' · ' + eloSourceLabel : 'Elo n/d · indisponible';
        const hasDyn = c.adj_ppm !== null && c.adj_ppm !== undefined && c.adj_ppm !== '' && Number.isFinite(Number(c.adj_ppm));
        const hasGoals = c.gf_pg !== null && c.gf_pg !== undefined && c.ga_pg !== null && c.ga_pg !== undefined && Number.isFinite(Number(c.gf_pg)) && Number.isFinite(Number(c.ga_pg));
        const hasO25 = c.over25_pct !== null && c.over25_pct !== undefined && Number.isFinite(Number(c.over25_pct));
        const hasBtts = c.btts_pct !== null && c.btts_pct !== undefined && Number.isFinite(Number(c.btts_pct));
        const dynLabel = hasHistory && hasDyn ? `Dyn. ${Number(c.adj_ppm).toFixed(2)} pts/m` : 'Dyn. n/d';
        const goalsLabel = hasHistory && hasGoals ? `Marqués ${Number(c.gf_pg).toFixed(2)}/m · Encaissés ${Number(c.ga_pg).toFixed(2)}/m` : 'Stats n/d';
        const o25Label = hasHistory && hasO25 ? `${c.over25_pct}%` : 'n/d';
        const bttsLabel = hasHistory && hasBtts ? `${c.btts_pct}%` : 'n/d';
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
            <span style="color:${st.tag ? st.accent : '#64748b'};font-weight:${st.tag ? '800' : '400'};font-family:var(--mono);">${r.rank ?? 'N/D'}</span>
            <span style="color:${st.accent};font-weight:${st.tag ? '800' : '600'};white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${r.team}${st.tag}</span>
            <span style="text-align:right;color:#94a3b8;font-family:var(--mono);">${r.played ?? 'N/D'}</span>
            <span style="text-align:right;color:${r.gd == null ? '#94a3b8' : (r.gd >= 0 ? '#34d399' : '#f87171')};font-family:var(--mono);">${r.gd == null ? 'N/D' : (r.gd >= 0 ? '+' : '') + r.gd}</span>
            <span style="text-align:right;color:#f8fafc;font-weight:800;font-family:var(--mono);">${r.points ?? 'N/D'}</span>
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
              <span style="font-family:var(--mono);font-weight:800;color:#38bdf8;">${p.value ?? 'N/D'} ${unit}</span>
            </div>
          `).join('')}
        </div>
      `;
      host.innerHTML = renderList('⚽ MEILLEURS BUTEURS', sc, 'buts') + renderList('🎯 MEILLEURS PASSEURS', as, 'passes');
    } else if (activeView === 'history') {
      renderHistoricalView(league);
    }
  }

  async function initClubsData() {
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
        syncActiveMatchContext(null);
      }
    } catch (e) {}

  }

  
  function bindTabSwitch() {
    const subtabs = document.getElementById('clubs-subtabs');
    if (subtabs && !subtabs.dataset.bound) {
      subtabs.dataset.bound = 'true';
      subtabs.addEventListener('click', event => {
        const btn = event.target.closest('button[data-cview]');
        if (!btn || !subtabs.contains(btn)) return;
        activeView = btn.getAttribute('data-cview') || 'clubs';
        subtabs.querySelectorAll('button[data-cview]').forEach(item => {
          item.className = item === btn ? 'btn btn-primary' : 'btn btn-secondary';
          item.setAttribute('aria-pressed', item === btn ? 'true' : 'false');
        });
        renderClubsView();
      });
    }
    document.querySelectorAll('.nav-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        const target = btn.getAttribute('data-target');
        if (!target) return;
        document.querySelectorAll('.nav-btn').forEach(b => b.classList.toggle('active', b === btn));
        document.querySelectorAll('.tab-panel, main > section').forEach(sec => {
          sec.style.display = (sec.id === target) ? 'block' : 'none';
        });
        if (target === 'tab-clubs' && !intelData) {
          initClubsData();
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
    initClubsData();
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
