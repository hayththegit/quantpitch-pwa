(function () {
  let allOptions = [];
  let selectedDay = '';
  let historyTab = 'h2h';

  const host = () => document.getElementById('qp-match-details');
  const esc = value => String(value ?? '').replace(/[&<>"']/g, character => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[character]);

  function formatNumber(value, digits = 2) {
    if (value === null || value === undefined || value === '') return 'N/D';
    const number = Number(value);
    return Number.isFinite(number) ? number.toFixed(digits) : 'N/D';
  }

  function provenanceHtml(match) {
    const provenance = match.data_provenance || {};
    const team = provenance.team_metrics || {};
    const baseline = provenance.league_baseline || {};
    const history = provenance.history || {};
    const fixture = provenance.fixture?.source || match.fixture_source || 'N/D';
    const sourceSample = item => item?.source
      ? esc(item.source) + ' · ' + esc(item.sample_matches ?? 'N/D') + ' matchs'
      : 'N/D';
    const baselineText = baseline.source
      ? esc(baseline.source) + ' · ' + esc(baseline.sample_matches ?? 'N/D') + ' matchs'
      : 'N/D';
    const historyText = history.status === 'available'
      ? 'Football-Data.co.uk · ' + esc(history.valid_matches ?? 'N/D') + ' matchs valides'
      : history.status === 'schema_mismatch'
        ? 'Format de source incompatible'
        : history.status === 'no_valid_matches'
          ? 'Aucun match historique valide'
          : 'Historique indisponible';
    const labels = {
      home_observed_xg_missing: 'xG domicile indisponible',
      away_observed_xg_missing: 'xG extérieur indisponible',
      home_observed_xg_low_sample: 'Échantillon xG domicile faible',
      away_observed_xg_low_sample: 'Échantillon xG extérieur faible',
      league_home_baseline_missing: 'Moyenne de buts domicile indisponible',
      league_away_baseline_missing: 'Moyenne de buts extérieur indisponible',
      league_baseline_source_partial: 'Source de moyenne de ligue partiellement invalide',
      home_history_missing: 'Historique domicile absent',
      away_history_missing: 'Historique extérieur absent',
      home_history_low_sample: 'Historique domicile limité',
      away_history_low_sample: 'Historique extérieur limité',
      history_matches_missing: 'Historique global absent',
      history_invalid_dates_present: 'Dates historiques invalides écartées',
      history_invalid_scores_present: 'Scores historiques invalides écartés',
      history_source_partial: 'Source historique partiellement indisponible',
      history_schema_mismatch: 'Format CSV historique incompatible',
      history_enrichment_failed: 'Enrichissement historique en échec'
    };
    const flags = (match.quality_flags || []).map(flag => esc(labels[flag] || flag));
    return `
      <section class="history-note">
        <strong>Provenance et qualité des données</strong>
        <div>Rencontre : ${esc(fixture)}</div>
        <div>xG/xGA historiques — domicile : ${sourceSample(team.home)} · extérieur : ${sourceSample(team.away)}</div>
        <div>Moyennes observées de la compétition : ${baselineText}</div>
        <div>Historique : ${historyText}</div>
        <div>Indicateurs qualité : ${flags.length ? flags.join(' · ') : 'aucun indicateur de manque signalé'}</div>
      </section>`;
  }

  function formHtml(form) {
    if (!Array.isArray(form) || !form.length) return '<span class="helper-text">N/D</span>';
    return form.map(result => {
      const normalized = result === 'V' || result === 'W' ? 'V' : (result === 'N' ? 'N' : 'D');
      const bg = normalized === 'V' ? 'rgba(16,185,129,.18)' : normalized === 'N' ? 'rgba(245,158,11,.18)' : 'rgba(248,113,113,.18)';
      const color = normalized === 'V' ? '#34d399' : normalized === 'N' ? '#fbbf24' : '#f87171';
      return '<span style="display:inline-flex;align-items:center;justify-content:center;width:22px;height:22px;border-radius:5px;margin-right:3px;background:' + bg + ';color:' + color + ';font-weight:800;">' + normalized + '</span>';
    }).join('');
  }

  function goalHtml(goals) {
    const played = Number(goals?.played ?? goals?.m ?? 0);
    const gf = Number(goals?.scored ?? goals?.gf ?? 0);
    const ga = Number(goals?.conceded ?? goals?.ga ?? 0);
    if (!Number.isFinite(played) || played <= 0 || !Number.isFinite(gf) || !Number.isFinite(ga)) {
      return '<div class="helper-text">Statistiques de buts historiques indisponibles.</div>';
    }
    return '<div class="history-kpis history-kpis-two">' +
      '<div class="history-kpi"><strong>' + formatNumber(gf / played) + '</strong><span>buts marqués / match</span></div>' +
      '<div class="history-kpi"><strong>' + formatNumber(ga / played) + '</strong><span>buts encaissés / match</span></div>' +
      '</div><div class="helper-text">' + played + ' matchs référencés · ' + gf + ' buts marqués · ' + ga + ' encaissés</div>';
  }

  function trendsHtml(trends) {
    if (!trends || !Number.isFinite(Number(trends.n)) || Number(trends.n) <= 0) {
      return '<div class="helper-text">Tendances historiques : N/D</div>';
    }
    const n = Number(trends.n);
    return '<div class="helper-text">Sur ' + n + ' matchs observés : Over 2,5 ' +
      Number(trends.over25 || 0) + '/' + n + ' · BTTS ' + Number(trends.btts || 0) + '/' + n + '</div>';
  }

  function historyRows(match, details) {
    if (historyTab === 'h2h') {
      const rows = details.h2h || [];
      if (!rows.length) return '<div class="helper-text">Aucune confrontation directe récente dans l’archive.</div>';
      return rows.map(row => {
        const score = row.score ?? row.s ?? (row.hg != null && row.ag != null ? row.hg + '-' + row.ag : 'N/D');
        return '<div class="history-row"><span class="history-sample">' + esc(row.d || row.date || 'N/D') +
          '</span><span class="history-team">' + esc(row.h || row.home || match.home) + ' — ' +
          esc(row.a || row.away || match.away) + '</span><strong class="history-rate">' + esc(score) + '</strong></div>';
      }).join('');
    }
    const isHome = historyTab === 'home';
    const list = isHome ? (details.home_recent || []) : (details.away_recent || []);
    const teamName = isHome ? match.home : match.away;
    if (!list.length) return '<div class="helper-text">Aucun match récent exploitable pour ce profil.</div>';
    return '<div class="helper-text">Historique récent toutes compétitions — ' + esc(teamName) + '</div>' +
      list.map(row => '<div class="history-row">' +
        '<span class="history-sample">' + esc(row.d || 'N/D') + '</span>' +
        '<span class="history-team">' + esc(row.opp || 'Adversaire N/D') + ' · ' + esc(row.v === 'D' ? 'domicile' : 'extérieur') + '</span>' +
        '<strong class="history-rate">' + esc(row.gf ?? 'N/D') + '-' + esc(row.ga ?? 'N/D') + '</strong>' +
      '</div>').join('');
  }

  function renderDetails(match) {
    const target = host();
    if (!target) return;
    if (!match) {
      target.innerHTML = '<div class="card-header"><span class="card-title">HISTORIQUE ET STATISTIQUES OBSERVÉES</span></div><div class="qp-empty-state">Aucune rencontre sélectionnée.</div>';
      return;
    }
    const details = match.details || {};
    const homeGoals = details.home_goals || {};
    const awayGoals = details.away_goals || {};
    const homeTrends = details.home_trends || {};
    const awayTrends = details.away_trends || {};
    const intel = details.intel || {};
    target.innerHTML = `
      <div class="card-header"><span class="card-title">HISTORIQUE OBSERVÉ · ${esc(match.home)} — ${esc(match.away)}</span></div>
      <div class="helper-text">${esc(match.league || 'Compétition non indiquée')} · ${esc(match.kickoff_utc || match.kickoff || 'Date non vérifiée')}</div>
      ${provenanceHtml(match)}
      <div class="history-panel">
        <div class="history-panel-heading">Forme historique — cinq derniers matchs disponibles</div>
        <div class="grid-2">
          <div><strong>${esc(match.home)}</strong><div style="margin:6px 0;">${formHtml(details.home_form)}</div>${goalHtml(homeGoals)}${trendsHtml(homeTrends)}</div>
          <div><strong>${esc(match.away)}</strong><div style="margin:6px 0;">${formHtml(details.away_form)}</div>${goalHtml(awayGoals)}${trendsHtml(awayTrends)}</div>
        </div>
        <div class="history-panel-heading" style="margin-top:14px;">Repères Elo historiques</div>
        <div class="history-kpis history-kpis-two">
          <div class="history-kpi"><strong>${intel.home_elo == null ? 'N/D' : formatNumber(intel.home_elo, 0)}</strong><span>Elo domicile</span></div>
          <div class="history-kpi"><strong>${intel.away_elo == null ? 'N/D' : formatNumber(intel.away_elo, 0)}</strong><span>Elo extérieur</span></div>
        </div>
        <p class="helper-text">Les valeurs présentées décrivent uniquement des rencontres déjà observées. Elles ne constituent pas une estimation du résultat de cette rencontre.</p>
      </div>
      <div class="history-panel">
        <div class="history-panel-heading">Archives des rencontres</div>
        <div style="display:flex;gap:6px;margin:8px 0;flex-wrap:wrap;">
          <button type="button" class="btn btn-secondary" data-history-tab="h2h">Confrontations directes</button>
          <button type="button" class="btn btn-secondary" data-history-tab="home">${esc(match.home)} (5)</button>
          <button type="button" class="btn btn-secondary" data-history-tab="away">${esc(match.away)} (5)</button>
        </div>
        <div id="qp-history-rows">${historyRows(match, details)}</div>
      </div>`;
    target.querySelectorAll('[data-history-tab]').forEach(button => {
      button.addEventListener('click', () => {
        historyTab = button.dataset.historyTab;
        renderDetails(match);
      });
    });
  }

  function snapshotOptions() {
    const select = document.getElementById('auto-match-select');
    if (!select) return;
    allOptions = [...select.options].map(option => ({
      value: option.value,
      text: option.textContent,
      day: (typeof loadedMatches !== 'undefined' &&
        (loadedMatches[Number(option.value)]?.kickoff_utc || loadedMatches[Number(option.value)]?.kickoff)?.slice(0, 10)) ||
        (option.textContent.match(/\d{4}-\d{2}-\d{2}/) || [])[0] || ''
    }));
  }

  function filterByDay() {
    const select = document.getElementById('auto-match-select');
    if (!select || !allOptions.length) return;
    const previous = select.value;
    const matches = selectedDay
      ? allOptions.filter(option => option.value !== '' && option.day === selectedDay)
      : allOptions.filter(option => option.value !== '');
    const empty = { ...(allOptions.find(option => option.value === '') || { value: '', text: 'Sélectionner une rencontre', day: '' }), text: '-- Rencontres (' + matches.length + ') --' };
    const filtered = [empty, ...matches];
    select.innerHTML = '';
    filtered.forEach(option => {
      const element = document.createElement('option');
      element.value = option.value;
      element.textContent = option.text;
      select.appendChild(element);
    });
    select.value = filtered.some(option => option.value === previous) ? previous : '';
    select.dispatchEvent(new Event('change', { bubbles: true }));
  }

  function injectCalendarBar() {
    const select = document.getElementById('auto-match-select');
    const card = select?.closest('.card');
    if (!card || !allOptions.length) return;
    const counts = {};
    allOptions.forEach(option => { if (option.day) counts[option.day] = (counts[option.day] || 0) + 1; });
    const days = Object.keys(counts).sort();
    let wrap = document.getElementById('qp-calendar-wrap');
    if (!wrap) {
      wrap = document.createElement('div');
      wrap.id = 'qp-calendar-wrap';
      wrap.style.cssText = 'margin:8px 0 10px 0;';
      const field = card.querySelector('.field');
      if (field) field.insertAdjacentElement('afterend', wrap);
    }
    const pills = [{ day: '', label: 'Toutes (' + Math.max(0, allOptions.length - 1) + ')' }]
      .concat(days.slice(0, 10).map(day => ({ day, label: day.slice(8, 10) + '/' + day.slice(5, 7) + ' (' + counts[day] + ')' })));
    wrap.innerHTML = `
      <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px;">
        <span class="helper-text">Filtrer par date :</span>
        <input type="date" id="qp-date-picker" value="${esc(selectedDay)}" style="flex:1;padding:6px 10px;border-radius:8px;border:1px solid rgba(255,255,255,.18);background:#0f172a;color:#f8fafc;font-size:13px;">
        ${selectedDay ? '<button type="button" id="qp-date-clear" class="btn btn-secondary">Effacer</button>' : ''}
      </div>
      <div style="display:flex;gap:6px;overflow-x:auto;padding-bottom:4px;">
        ${pills.map(pill => '<button type="button" class="btn btn-secondary qp-day-pill" data-day="' + esc(pill.day) + '">' + esc(pill.label) + '</button>').join('')}
      </div>`;
    document.getElementById('qp-date-picker')?.addEventListener('change', event => {
      selectedDay = event.target.value;
      injectCalendarBar();
      filterByDay();
    });
    document.getElementById('qp-date-clear')?.addEventListener('click', () => {
      selectedDay = '';
      injectCalendarBar();
      filterByDay();
    });
    wrap.querySelectorAll('.qp-day-pill').forEach(button => button.addEventListener('click', () => {
      selectedDay = button.dataset.day || '';
      injectCalendarBar();
      filterByDay();
    }));
  }

  document.addEventListener('change', event => {
    if (event.target?.id === 'auto-match-select') {
      const match = event.target.value === '' || typeof loadedMatches === 'undefined'
        ? null : loadedMatches[Number(event.target.value)];
      renderDetails(match || null);
    }
    if (event.target?.id === 'league-filter-select') {
      setTimeout(() => { snapshotOptions(); injectCalendarBar(); filterByDay(); }, 0);
    }
  });

  window.addEventListener('quantpitch:match-cleared', () => renderDetails(null));
  const boot = setInterval(() => {
    const select = document.getElementById('auto-match-select');
    if (select && select.options.length > 1) {
      clearInterval(boot);
      snapshotOptions();
      injectCalendarBar();
    }
  }, 100);
})();