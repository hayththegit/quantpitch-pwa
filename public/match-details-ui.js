(function () {
  let allOptions = [];
  let selectedDay = '';

  const badge = (r) => {
    const c = r === 'W' ? '#16a34a' : r === 'D' ? '#d97706' : '#dc2626';
    const l = r === 'W' ? 'V' : r === 'D' ? 'N' : 'D';
    return `<span style="display:inline-block;width:20px;height:20px;line-height:20px;text-align:center;border-radius:4px;background:${c};color:#fff;font-size:11px;font-weight:700;margin-right:3px;">${l}</span>`;
  };

  function extractDay(text) {
    const m = (text || "").match(/(\d{4}-\d{2}-\d{2})/);
    return m ? m[1] : "";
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
    const required = [m.home_xg, m.home_xga, m.away_xg, m.away_xga, m.league_home, m.league_away];
    if (required.some(value => value === null || value === undefined || String(value).trim() === '' || !Number.isFinite(Number(value)))) return null;
    const rho = m.details?.intel?.league_rho;
    try {
      const model = window.QPModel.computeMatchModel({
        homeXg: m.home_xg, homeXga: m.home_xga,
        awayXg: m.away_xg, awayXga: m.away_xga,
        leagueHome: m.league_home, leagueAway: m.league_away,
        rho: Number.isFinite(rho) ? rho : -0.08
      });
      return { p1: model.p1, px: model.px, p2: model.p2, lambdaH: model.lambdaH, lambdaA: model.lambdaA, po25: model.o25, pu25: model.u25, pbtts: model.bttsYes };
    } catch (_) {
      return null;
    }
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

  function qpEscape(value) {
    return String(value ?? '').replace(/[&<>"']/g, (char) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
    })[char]);
  }

  function qpDataProvenance(match) {
    const provenance = match.data_provenance || {};
    const teamMetrics = provenance.team_metrics || {};
    const league = provenance.league_baseline || {};
    const history = provenance.history || {};
    const fixtureSource = (provenance.fixture && provenance.fixture.source) || match.fixture_source || 'N/D';
    const rho = match.details && match.details.intel && match.details.intel.league_rho;
    const rhoLabel = Number.isFinite(rho) ? `ρ ligue estimé : ${rho}` : 'ρ ligue : prior modèle provisoire (−0,08), non estimé';
    const sampleLabel = (entry) => entry && entry.source
      ? `${entry.source} · ${entry.sample_matches ?? 0} matchs`
      : 'N/D';
    const baselineLabel = league.source
      ? `${league.source} · ${league.sample_matches ?? 0} matchs${league.invalid_rows ? ` · ${league.invalid_rows} lignes écartées` : ''}`
      : 'N/D';
    const historyLabel = history.status === 'available'
      ? `Football-Data.co.uk · ${history.valid_matches ?? 0} matchs`
      : history.status === 'schema_mismatch'
        ? 'CSV historique : colonnes incompatibles'
        : history.status === 'no_valid_matches'
          ? 'Aucun match historique valide'
          : 'Historique indisponible';
    const proxySource = match.estimated_metrics && match.estimated_metrics.source;
    const flagLabels = {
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
    const flags = (match.quality_flags || []).map(flag => qpEscape(flagLabels[flag] || flag));
    return `<div style="margin-bottom:10px;padding:8px 10px;border-radius:8px;background:#0b1220;border:1px solid #1e293b;font-size:10.5px;line-height:1.5;color:#94a3b8;">
      <strong style="color:#cbd5e1;">Provenance des données</strong><br>
      Rencontre : ${qpEscape(fixtureSource)}<br>
      xG/xGA observés — domicile : ${qpEscape(sampleLabel(teamMetrics.home))} · extérieur : ${qpEscape(sampleLabel(teamMetrics.away))}<br>
      Moyennes de buts de ligue : ${qpEscape(baselineLabel)}<br>
      Historique : ${qpEscape(historyLabel)}<br>
      ${qpEscape(rhoLabel)}<br>
      ${proxySource ? `Proxy tirs séparé (non xG) : ${qpEscape(proxySource)}<br>` : ''}
      Qualité : ${flags.length ? flags.join(' · ') : 'aucun indicateur de manque signalé'}
    </div>`;
  }

  function renderTopSignals() {
    if (typeof loadedMatches === 'undefined' || !Array.isArray(loadedMatches)) return;
    const host = document.getElementById('qp-top-signals') || (() => {
      const card = document.createElement('section');
      card.id = 'qp-top-signals';
      card.className = 'card';
      card.style.marginBottom = '14px';
      const analyze = document.getElementById('tab-analyze');
      const anchor = analyze && analyze.querySelector('.card');
      if (anchor) anchor.insertAdjacentElement('afterend', card);
      return card;
    })();
    if (!host) return;

    const scheduled = loadedMatches.filter((match) => {
      const status = String(match.status || '').toUpperCase();
      return ['SCHEDULED', 'TIMED', 'STATUS_SCHEDULED', 'STATUS_PRE_EVENT'].includes(status);
    });
    const dayInput = document.querySelector('#qp-date-picker');
    const day = selectedDay || (dayInput && dayInput.value) ||
      scheduled.map((m) => (m.kickoff_utc || m.kickoff || '').slice(0, 10)).filter(Boolean).sort()[0] || '';
    if (!day) {
      host.innerHTML = '<div class="card-header"><span class="card-title">COMPARAISON PRÉ-MATCH</span></div><div class="qp-empty-state">Aucune rencontre programmée à comparer.</div>';
      return;
    }

    const ranked = [];
    scheduled.forEach((match, index) => {
      if ((match.kickoff_utc || match.kickoff || '').slice(0, 10) !== day) return;
      if (match.data_quality !== 'full') return;
      const qualityFlags = new Set(match.quality_flags || []);
      const blockingQualityFlags = [
        'home_observed_xg_low_sample', 'away_observed_xg_low_sample',
        'home_history_low_sample', 'away_history_low_sample',
        'history_invalid_dates_present', 'history_invalid_scores_present',
        'history_source_partial', 'history_schema_mismatch'
      ];
      if (blockingQualityFlags.some(flag => qualityFlags.has(flag))) return;
      const details = match.details || {};
      const homeSample = Array.isArray(details.home_recent) ? details.home_recent.length : 0;
      const awaySample = Array.isArray(details.away_recent) ? details.away_recent.length : 0;
      if (homeSample < 5 || awaySample < 5) return;
      const required = [match.home_xg, match.home_xga, match.away_xg, match.away_xga, match.league_home, match.league_away];
      if (required.some(value => value === null || value === undefined || String(value).trim() === '' || !Number.isFinite(Number(value)))) return;
      let model;
      try {
        model = window.QPModel.computeMatchModel({
          homeXg: match.home_xg, homeXga: match.home_xga,
          awayXg: match.away_xg, awayXga: match.away_xga,
          leagueHome: match.league_home, leagueAway: match.league_away,
          rho: Number.isFinite(details.intel?.league_rho) ? details.intel.league_rho : -0.08
        });
      } catch (_) {
        return;
      }
      const outcomes = [
        { label: '1 · Domicile', probability: model.p1 },
        { label: 'X · Nul', probability: model.px },
        { label: '2 · Extérieur', probability: model.p2 }
      ].sort((a, b) => b.probability - a.probability);
      const sum = outcomes.reduce((total, outcome) => total + outcome.probability, 0);
      if (!outcomes.every((outcome) => Number.isFinite(outcome.probability)) || Math.abs(sum - 1) > 0.001) return;
      const gap = outcomes[0].probability - outcomes[1].probability;
      if (gap < 0.08) return;
      ranked.push({ match, index, model, outcomes, gap, homeSample, awaySample });
    });
    ranked.sort((a, b) => b.gap - a.gap ||
      Math.abs(Number(b.match.details?.intel?.elo_diff) || 0) - Math.abs(Number(a.match.details?.intel?.elo_diff) || 0) ||
      String(a.match.home || '').localeCompare(String(b.match.home || ''), 'fr'));
    const visible = ranked.slice(0, 6);
    const dayLabel = day.slice(8, 10) + '/' + day.slice(5, 7);
    host.innerHTML = `
      <div class="card-header"><span class="card-title">COMPARAISON PRÉ-MATCH · ${dayLabel} (${visible.length})</span></div>
      <p class="helper-text">Comparaison des probabilités 1/X/2 du même modèle que l’analyse du match. Filtre opérationnel : écart d’au moins 8 points, données complètes et 5 matchs récents par équipe. Ce seuil n’est pas calibré statistiquement et ne constitue pas une recommandation.</p>
      ${visible.length ? visible.map(({ match, index, outcomes, gap, homeSample, awaySample }) => {
        const rawTime = (match.kickoff_utc || match.kickoff || '').slice(11, 16);
        const time = match.kickoff_time_estimated || !rawTime ? 'Horaire à confirmer' : rawTime + ' UTC';
        const elo = Number(match.details?.intel?.elo_diff);
        const eloText = Number.isFinite(elo) ? (elo > 0 ? '+' : '') + Math.round(elo) : 'N/D';
        const probs = outcomes.map((outcome) => `${outcome.label}: ${(outcome.probability * 100).toFixed(1)} %`).join(' · ');
        return `<button type="button" class="qp-signal-card" data-qp-idx="${loadedMatches.indexOf(match)}" style="display:block;width:100%;text-align:left;padding:10px;margin:7px 0;border-radius:8px;background:#0b1220;border:1px solid #1e293b;color:inherit;cursor:pointer;">
          <strong>${qpEscape(match.home)} — ${qpEscape(match.away)}</strong>
          <div class="helper-text">${qpEscape(time)} · ${qpEscape(match.league || 'Compétition non indiquée')}</div>
          <div>${qpEscape(probs)}</div>
          <div class="helper-text">Écart principal : +${(gap * 100).toFixed(1)} points · Elo : ${qpEscape(eloText)} · Échantillon : ${homeSample}/${awaySample}</div>
          <div class="helper-text">Source : ${qpEscape(match.fixture_source || 'Source non indiquée')}</div>
        </button>`;
      }).join('') : '<div class="qp-empty-state">Aucune rencontre ne répond aux critères de comparaison pour cette date.</div>'}
    `;
    host.querySelectorAll('[data-qp-idx]').forEach((card) => {
      card.addEventListener('click', () => {
        const match = loadedMatches[Number(card.dataset.qpIdx)];
        if (match && typeof window.selectMatchById === 'function') {
          window.selectMatchById(match.id);
          document.getElementById('tab-analyze')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
      });
    });
  }

  let qpHelpOpen = false;

  let qpHasExplicitMatch = false;
  window.addEventListener('quantpitch:manual-run', (ev) => {
    qpHasExplicitMatch = false;
    qpCurrentMatch = null;
    const d = (ev && ev.detail) || {};
    const host = document.getElementById('qp-match-details');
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
    const host = document.getElementById('qp-match-details');
    if (host) host.innerHTML = `<div class="card-header"><span class="card-title">FORME, BUTS & HISTORIQUE</span></div><div class="qp-empty-state">Aucun match sélectionné. Choisis un match pour afficher la lecture, la forme et l'historique.</div>`;
  });

  function qpBuildStory(m, d) {
    const it = d.intel || {};
    const st = qpDcScan(m);
    if (!st) return 'Analyse descriptive disponible, mais calcul probabiliste indisponible : données xG/xGA ou moyennes de ligue manquantes.';
    const diff = Number.isFinite(it.elo_diff) ? it.elo_diff : null;
    const hN = qpShort(m.home), aN = qpShort(m.away);
    let force = diff === null
      ? 'Comparaison Elo indisponible : données de classement manquantes.'
      : `Écart Elo limité entre ${hN} et ${aN}`;
    if (diff !== null && diff >= 90) force = `Écart Elo marqué en faveur de ${hN} (+${diff})`;
    else if (diff !== null && diff >= 35) force = `Avantage Elo modéré pour ${hN} (+${diff})`;
    else if (diff !== null && diff <= -90) force = `Écart Elo marqué en faveur de ${aN} (+${-diff})`;
    else if (diff !== null && diff <= -35) force = `Avantage Elo modéré pour ${aN} (+${-diff})`;

    const totG = (st.lambdaH + st.lambdaA).toFixed(1);
    let pace = `Rythme modéré (${totG} buts attendus)`;
    if (st.po25 >= 0.65) pace = `Rencontre annoncée ouverte (${totG} buts attendus, Over 2.5 à ${(st.po25 * 100).toFixed(0)}%)`;
    else if (st.pu25 >= 0.62) pace = `Match fermé attendu (${totG} buts estimés, Under 2.5 à ${(st.pu25 * 100).toFixed(0)}%)`;
    if (st.pbtts >= 0.65) pace += ` avec deux attaques capables de marquer (BTTS ${(st.pbtts * 100).toFixed(0)}%)`;

    const c = Number.isFinite(it.confidence) ? it.confidence : null;
    const risk = c === null
      ? 'Indice heuristique indisponible : données insuffisantes.'
      : (c >= 72
        ? `Indice heuristique élevé (${c}/100) : repère descriptif non calibré, pas une probabilité.`
        : (c >= 52
          ? `Indice heuristique modéré (${c}/100) : repère descriptif non calibré.`
          : `Indice heuristique volatil (${c}/100) : résultats récents irréguliers, sans valeur prédictive garantie.`));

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

  function renderDetails(m) {
    qpCurrentMatch = m;
    qpSyncRho(m);
    setTimeout(() => renderTopSignals(), 20);
    const host = document.getElementById('qp-match-details') || (() => {
      const c = document.createElement('div');
      c.id = 'qp-match-details';
      c.className = 'card';
      c.style.marginBottom = '14px';
      const selRef = document.getElementById('matchSelect') || document.querySelectorAll('select')[1];
      const anchor = (selRef && selRef.closest('.card')) || document.querySelector('.card');
      if (anchor && anchor.parentNode) anchor.parentNode.insertBefore(c, anchor.nextSibling);
      return c;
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
      ${qpDataProvenance(m)}
      ${(() => {
        const it = d.intel || {};
        const diff = Number.isFinite(it.elo_diff) ? it.elo_diff : null;
        const dCol = diff === null ? '#94a3b8' : (diff > 25 ? '#34d399' : (diff < -25 ? '#f87171' : '#94a3b8'));
        const eloDiffText = diff === null ? 'N/D' : (diff >= 0 ? '+' : '') + diff;
        const cVal = Number.isFinite(it.confidence) ? it.confidence : null;
        const cCol = cVal === null ? '#94a3b8' : (cVal >= 72 ? '#34d399' : (cVal >= 52 ? '#fbbf24' : '#f87171'));
        const cHint = cVal === null ? 'N/D' : (cVal >= 72 ? 'Élevé' : (cVal >= 52 ? 'Modéré' : 'Volatil'));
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
            <div><strong style="color:#f8fafc;">• Indice interne :</strong> régularité des scores récents, sans valeur de probabilité ni garantie.</div>
            <div><strong style="color:#f8fafc;">• λ (Buts attendus) :</strong> moyenne de buts estimée par le modèle Poisson / Dixon-Coles.</div>
          </div>` : ''}
        </div>
        <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-bottom:10px;padding:7px 8px;border-radius:8px;background:#0b1220;border:1px solid #1e293b;font-size:11px;">
          <div><div style="color:#64748b;font-size:9.5px;">FORCE (ELO)</div><div style="color:#f8fafc;font-weight:700;">${it.home_elo ?? 'N/D'} · ${it.away_elo ?? 'N/D'} <span style="color:${dCol};">(${eloDiffText})</span></div></div>
          <div><div style="color:#64748b;font-size:9.5px;">DYNAMIQUE (5 M.)</div><div style="color:#e2e8f0;font-weight:700;font-size:10.5px;">${qpDynTag(it.home_adj_ppm)}</div><div style="color:#94a3b8;font-size:10px;">vs ${qpDynTag(it.away_adj_ppm)}</div></div>
          <div style="text-align:right;"><div style="color:#64748b;font-size:9.5px;">INDICE HEURISTIQUE</div><div style="color:${cCol};font-weight:800;">${cVal === null ? 'N/D' : cVal + '/100'}</div><div style="color:${cCol};font-size:10px;">${cHint}</div></div>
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
      day: (typeof loadedMatches !== "undefined" && (loadedMatches[Number(o.value)]?.kickoff_utc || loadedMatches[Number(o.value)]?.kickoff)?.slice(0, 10)) || extractDay(o.textContent)
    }));
  }

  function filterByDay() {
    const sel = document.getElementById('auto-match-select');
    if (!sel || !allOptions.length) return;
    const prev = sel.value;
    const matchesForDay = selectedDay
      ? allOptions.filter(o => o.value !== '' && o.day === selectedDay)
      : allOptions.filter(o => o.value !== '');
    const emptyOption = {
      ...(allOptions.find(o => o.value === '') || { value: '', text: '-- Sélectionner un match --', day: '' }),
      text: `-- Match (${matchesForDay.length}) --`
    };
    const filtered = [emptyOption, ...matchesForDay];
    sel.innerHTML = '';
    filtered.forEach(o => {
      const opt = document.createElement('option');
      opt.value = o.value;
      opt.textContent = o.text;
      sel.appendChild(opt);
    });
    if (sel.options.length > 0) {
      sel.value = filtered.some(o => o.value === prev) ? prev : '';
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
      picker.onchange = () => { selectedDay = picker.value; injectCalendarBar(); filterByDay(); renderTopSignals(); };
    }
    const clr = document.getElementById('qp-date-clear');
    if (clr) {
      clr.onclick = () => { selectedDay = ''; injectCalendarBar(); filterByDay(); renderTopSignals(); };
    }
    wrap.querySelectorAll('.qp-day-pill').forEach(b => {
      b.onclick = () => { selectedDay = b.dataset.day; injectCalendarBar(); filterByDay(); renderTopSignals(); };
    });
  }

  document.addEventListener('change', (e) => {
    if (!e.target) return;
    if (e.target.id === 'league-filter-select') {
      setTimeout(() => { snapshotOptions(); injectCalendarBar(); filterByDay(); renderTopSignals(); }, 30);
    } else if (e.target.id === 'auto-match-select' && typeof loadedMatches !== 'undefined') {
      if (e.target.value === '') {
        qpHasExplicitMatch = false;
        qpCurrentMatch = null;
        const host = document.getElementById('qp-match-details');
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
      renderTopSignals();
      if (qpHasExplicitMatch && sel.value !== '' && typeof loadedMatches !== 'undefined') {
        renderDetails(loadedMatches[Number(sel.value)]);
      } else {
        const host = document.getElementById('qp-match-details');
        if (host) host.innerHTML = `<div class="card-header"><span class="card-title">FORME, BUTS & HISTORIQUE</span></div><div class="qp-empty-state">Aucun match sélectionné. Choisis un match pour afficher la lecture, la forme et l'historique.</div>`;
      }
    }
  }, 250);
})();

