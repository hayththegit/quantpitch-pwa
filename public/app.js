const STORAGE_SETTINGS = 'quantpitch_analytics_settings_v2';
const DEFAULT_SETTINGS = { rho: -0.08 };

let settings = loadSettings();
let lastModel = null;
let loadedMatches = [];
let hasUserSelectedMatch = false;

function loadSettings() {
  try {
    const raw = localStorage.getItem(STORAGE_SETTINGS) || localStorage.getItem('quantpitch_settings_v1');
    const parsed = raw ? JSON.parse(raw) : {};
    return { rho: finiteInput(parsed.rho, DEFAULT_SETTINGS.rho, -0.2, 0.2) };
  } catch {
    return { ...DEFAULT_SETTINGS };
  }
}

function saveSettings() {
  localStorage.setItem(STORAGE_SETTINGS, JSON.stringify(settings));
}

function finiteInput(value, fallback, min, max) {
  const n = Number(value);
  return value === '' || value == null || !Number.isFinite(n)
    ? fallback
    : Math.max(min, Math.min(max, n));
}

function readRequiredNumber(id, min, max) {
  const element = document.getElementById(id);
  if (!element || element.value.trim() === '') return null;
  const value = Number(element.value);
  return Number.isFinite(value) && value >= min && value <= max ? value : null;
}

function factorial(n) {
  let result = 1;
  for (let i = 2; i <= n; i++) result *= i;
  return result;
}

function poissonPmf(k, lambda) {
  if (lambda <= 0) return k === 0 ? 1 : 0;
  return (Math.pow(lambda, k) * Math.exp(-lambda)) / factorial(k);
}

function dixonColesTau(homeGoals, awayGoals, lambdaHome, lambdaAway, rho) {
  if (homeGoals === 0 && awayGoals === 0) return 1 - lambdaHome * lambdaAway * rho;
  if (homeGoals === 1 && awayGoals === 0) return 1 + lambdaAway * rho;
  if (homeGoals === 0 && awayGoals === 1) return 1 + lambdaHome * rho;
  if (homeGoals === 1 && awayGoals === 1) return 1 - rho;
  return 1;
}

function computeMatchModel(params) {
  const required = ['homeXg', 'homeXga', 'awayXg', 'awayXga', 'leagueHome', 'leagueAway'];
  const values = required.map(key => params[key]);
  if (values.some(value => value === null || value === undefined || String(value).trim() === '' || !Number.isFinite(Number(value)))) {
    throw new Error('Le modèle nécessite des valeurs xG/xGA et des moyennes de ligue vérifiées.');
  }
  const [homeXg, homeXga, awayXg, awayXga, leagueHome, leagueAway] = values.map(Number);
  if ([homeXg, homeXga, awayXg, awayXga].some(value => value < 0 || value > 10) ||
      [leagueHome, leagueAway].some(value => value < 0.2 || value > 5)) {
    throw new Error('Une ou plusieurs entrées sont hors des plages autorisées.');
  }
  const lambdaHome = Math.min(12, Math.max(0.05, homeXg * awayXga / leagueHome));
  const lambdaAway = Math.min(12, Math.max(0.05, awayXg * homeXga / leagueAway));
  const maxLambda = Math.max(lambdaHome, lambdaAway);
  const maxGoals = Math.min(30, Math.max(12, Math.ceil(maxLambda + 8 * Math.sqrt(maxLambda))));
  const rho = finiteInput(params.rho, DEFAULT_SETTINGS.rho, -0.2, 0.2);
  const safeRho = Math.min(Math.max(rho, -1 / Math.max(1, maxLambda)), 0.99, 1 / (lambdaHome * lambdaAway));

  const matrix = [];
  let probabilityMass = 0;
  for (let home = 0; home <= maxGoals; home++) {
    const row = [];
    const pHome = poissonPmf(home, lambdaHome);
    for (let away = 0; away <= maxGoals; away++) {
      const probability = pHome * poissonPmf(away, lambdaAway) *
        dixonColesTau(home, away, lambdaHome, lambdaAway, safeRho);
      row.push(probability);
      probabilityMass += probability;
    }
    matrix.push(row);
  }

  if (!Number.isFinite(probabilityMass) || probabilityMass <= 0) {
    throw new Error('La distribution du modèle est invalide.');
  }

  let homeWin = 0;
  let draw = 0;
  let awayWin = 0;
  let bothTeamsScore = 0;
  const totalGoals = Array((maxGoals * 2) + 1).fill(0);
  const exactScores = [];

  for (let home = 0; home <= maxGoals; home++) {
    for (let away = 0; away <= maxGoals; away++) {
      matrix[home][away] /= probabilityMass;
      const probability = matrix[home][away];
      totalGoals[home + away] += probability;
      if (home > away) homeWin += probability;
      else if (home === away) draw += probability;
      else awayWin += probability;
      if (home > 0 && away > 0) bothTeamsScore += probability;
      exactScores.push({ score: home + '-' + away, probability });
    }
  }

  exactScores.sort((a, b) => b.probability - a.probability);
  const goalTotals = totalGoals.map((probability, goals) => ({ goals, probability }));
  const overUnder = [];
  for (let line = 0.5; line <= 6.5; line += 1) {
    const firstOver = Math.floor(line) + 1;
    const over = totalGoals.slice(firstOver).reduce((sum, value) => sum + value, 0);
    overUnder.push({ line, over, under: Math.max(0, 1 - over) });
  }

  const over25 = overUnder.find(item => item.line === 2.5)?.over ?? 0;
  return {
    lambdaH: lambdaHome,
    lambdaA: lambdaAway,
    rho: safeRho,
    p1: homeWin,
    px: draw,
    p2: awayWin,
    bothTeamsScore,
    bttsYes: bothTeamsScore,
    noBothTeamsScore: 1 - bothTeamsScore,
    o25: over25,
    u25: 1 - over25,
    goalTotals,
    overUnder,
    matrix,
    topScores: exactScores.slice(0, 8),
    probabilityMassBeforeNormalization: probabilityMass,
    probabilityMassAfterNormalization: matrix.flat().reduce((sum, value) => sum + value, 0)
  };
}

window.QPModel = { computeMatchModel };

function fmtPct(value) {
  return (value * 100).toFixed(1) + ' %';
}

function setText(id, value) {
  const element = document.getElementById(id);
  if (element) element.textContent = value;
}

function renderEmptyAnalysis(message) {
  lastModel = null;
  setText('res-lambda-h', '--');
  setText('res-lambda-a', '--');
  setText('dc-indicator', 'Dixon-Coles ρ : --');
  setText('txt-p1', 'Domicile : --');
  setText('txt-px', 'Nul : --');
  setText('txt-p2', 'Extérieur : --');
  setText('lbl-lambda-h', 'λ Domicile');
  setText('lbl-lambda-a', 'λ Extérieur');
  ['bar-p1', 'bar-px', 'bar-p2'].forEach(id => {
    const element = document.getElementById(id);
    if (element) element.style.width = '0%';
  });
  setText('analysis-status', message);
  const derived = document.getElementById('derived-markets-list');
  const scores = document.getElementById('top-scores-list');
  const matrix = document.getElementById('score-matrix');
  if (derived) derived.innerHTML = '<div class="qp-empty-state">Aucune sortie statistique disponible.</div>';
  if (scores) scores.innerHTML = '<div class="qp-empty-state">En attente de données suffisantes.</div>';
  if (matrix) matrix.innerHTML = '';
}

function renderProbabilityMatrix(model) {
  const host = document.getElementById('score-matrix');
  if (!host) return;
  const max = 5;
  let html = '<div class="matrix-cell matrix-header">D/E</div>';
  for (let away = 0; away <= max; away++) {
    html += '<div class="matrix-cell matrix-header">' + away + '</div>';
  }
  for (let home = 0; home <= max; home++) {
    html += '<div class="matrix-cell matrix-header">' + home + '</div>';
    for (let away = 0; away <= max; away++) {
      const probability = model.matrix[home][away] || 0;
      const alpha = Math.min(0.45, probability * 3.2).toFixed(2);
      html += '<div class="matrix-cell" style="background:rgba(16,185,129,' + alpha + ')">' +
        fmtPct(probability) + '</div>';
    }
  }
  host.innerHTML = html;
}

function runAnalysis() {
  const homeName = document.getElementById('home-name').value.trim() || 'Domicile';
  const awayName = document.getElementById('away-name').value.trim() || 'Extérieur';
  const required = {
    homeXg: readRequiredNumber('home-xg', 0, 10),
    homeXga: readRequiredNumber('home-xga', 0, 10),
    awayXg: readRequiredNumber('away-xg', 0, 10),
    awayXga: readRequiredNumber('away-xga', 0, 10),
    leagueHome: readRequiredNumber('league-home-avg', 0.2, 5),
    leagueAway: readRequiredNumber('league-away-avg', 0.2, 5)
  };

  const missing = Object.entries(required).filter(([, value]) => value === null).map(([key]) => key);
  if (missing.length) {
    renderEmptyAnalysis('Calcul impossible : données manquantes ou invalides (' + missing.join(', ') + '). Aucune valeur de remplacement ne sera inventée.');
    return;
  }

  try {
    lastModel = {
      homeName,
      awayName,
      ...computeMatchModel({ ...required, rho: settings.rho })
    };
  } catch (error) {
    renderEmptyAnalysis(error.message || 'Le calcul a échoué.');
    return;
  }

  setText('res-lambda-h', lastModel.lambdaH.toFixed(2));
  setText('res-lambda-a', lastModel.lambdaA.toFixed(2));
  setText('lbl-lambda-h', 'λ ' + homeName);
  setText('lbl-lambda-a', 'λ ' + awayName);
  setText('dc-indicator', 'Dixon-Coles ρ = ' + lastModel.rho.toFixed(3));
  setText('txt-p1', 'Domicile : ' + fmtPct(lastModel.p1));
  setText('txt-px', 'Nul : ' + fmtPct(lastModel.px));
  setText('txt-p2', 'Extérieur : ' + fmtPct(lastModel.p2));

  ['p1', 'px', 'p2'].forEach(key => {
    const value = lastModel[key] * 100;
    const bar = document.getElementById('bar-' + key);
    if (bar) bar.style.width = value + '%';
  });

  const rows = [
    { label: 'Probabilité victoire domicile', probability: lastModel.p1 },
    { label: 'Probabilité match nul', probability: lastModel.px },
    { label: 'Probabilité victoire extérieur', probability: lastModel.p2 },
    { label: 'Probabilité deux équipes marquent', probability: lastModel.bothTeamsScore },
    { label: 'Probabilité au moins 3 buts', probability: lastModel.overUnder.find(x => x.line === 2.5)?.over ?? 0 }
  ];
  const derived = document.getElementById('derived-markets-list');
  derived.innerHTML = rows.map(row =>
    '<div class="market-row"><span>' + row.label + '</span><strong class="mono">' +
    fmtPct(row.probability) + '</strong></div>'
  ).join('');

  const scores = document.getElementById('top-scores-list');
  scores.innerHTML = lastModel.topScores.map(score =>
    '<div class="market-row"><span>Score ' + score.score + '</span><strong class="mono">' +
    fmtPct(score.probability) + '</strong></div>'
  ).join('');

  renderProbabilityMatrix(lastModel);
  setText('analysis-status', 'Calcul effectué. La qualité et la calibration du modèle restent à mesurer sur des résultats historiques hors échantillon.');
  window.dispatchEvent(new CustomEvent('quantpitch:manual-run', {
    detail: { home: homeName, away: awayName }
  }));
}

function renderMatchOptions(leagueFilter = 'ALL') {
  const select = document.getElementById('auto-match-select');
  if (!select) return;
  const filtered = loadedMatches.map((match, index) => ({ ...match, index }))
    .filter(match => leagueFilter === 'ALL' || match.league === leagueFilter);
  select.innerHTML = '<option value="">— Sélectionner une rencontre (' + filtered.length + ') —</option>' +
    filtered.map(match =>
      '<option value="' + match.index + '">' +
      (match.kickoff ? match.kickoff.slice(5, 16) + ' · ' : '') +
      match.home + ' vs ' + match.away + '</option>'
    ).join('');
}

function applyMatchToForm(match) {
  if (!match) return;
  document.getElementById('home-name').value = match.home || '';
  document.getElementById('away-name').value = match.away || '';
  const fields = [
    ['home-xg', match.home_xg],
    ['home-xga', match.home_xga],
    ['away-xg', match.away_xg],
    ['away-xga', match.away_xga],
    ['league-home-avg', match.league_home],
    ['league-away-avg', match.league_away]
  ];
  fields.forEach(([id, value]) => {
    document.getElementById(id).value =
      value !== null && value !== undefined && Number.isFinite(Number(value)) ? value : '';
  });
  hasUserSelectedMatch = true;
  runAnalysis();
  window.dispatchEvent(new CustomEvent('quantpitch:match-selected', { detail: match }));
}

window.selectMatchById = function(matchId) {
  const index = loadedMatches.findIndex(match => String(match.id) === String(matchId));
  if (index < 0) return null;
  const select = document.getElementById('auto-match-select');
  if (select) {
    if (![...select.options].some(option => option.value === String(index))) {
      const match = loadedMatches[index];
      const option = document.createElement('option');
      option.value = String(index);
      option.textContent = (match.kickoff || '').slice(11, 16) + ' · ' + match.home + ' — ' + match.away;
      select.appendChild(option);
    }
    select.value = String(index);
  }
  applyMatchToForm(loadedMatches[index]);
  return loadedMatches[index];
};

async function loadDailyMatches() {
  const select = document.getElementById('auto-match-select');
  const leagueSelect = document.getElementById('league-filter-select');
  const status = document.getElementById('feed-status-label');
  try {
    const response = await fetch('./data/matches.json', { cache: 'no-cache' });
    if (!response.ok) throw new Error('Flux de rencontres indisponible');
    const payload = await response.json();
    loadedMatches = Array.isArray(payload.matches) ? payload.matches : [];
    window.loadedMatches = loadedMatches;
    if (payload.updated_at) {
      status.textContent = 'Rencontres : ' + loadedMatches.length + ' · Mise à jour ' + payload.updated_at.slice(0, 10);
    }
    const leagues = [...new Set(loadedMatches.map(match => match.league).filter(Boolean))].sort();
    leagueSelect.innerHTML = '<option value="ALL">Toutes les compétitions (' + loadedMatches.length + ')</option>' +
      leagues.map(league => '<option value="' + league + '">' + league + '</option>').join('');
    leagueSelect.addEventListener('change', () => renderMatchOptions(leagueSelect.value));
    renderMatchOptions();
  } catch (error) {
    select.innerHTML = '<option value="">Flux indisponible — saisie manuelle</option>';
    status.textContent = 'Impossible de charger le calendrier : ' + error.message;
    window.loadedMatches = [];
  }
}

function hydrateSettings() {
  document.getElementById('set-rho').value = settings.rho;
}

document.getElementById('auto-match-select').addEventListener('change', event => {
  const match = loadedMatches[Number(event.target.value)];
  if (match) applyMatchToForm(match);
});

document.getElementById('btn-run-model').addEventListener('click', () => {
  hasUserSelectedMatch = true;
  runAnalysis();
});

document.getElementById('btn-save-settings').addEventListener('click', () => {
  settings.rho = finiteInput(document.getElementById('set-rho').value, DEFAULT_SETTINGS.rho, -0.2, 0.2);
  saveSettings();
  hydrateSettings();
  if (hasUserSelectedMatch) runAnalysis();
  alert('Paramètres enregistrés.');
});

document.querySelectorAll('.nav-btn').forEach(button => {
  button.addEventListener('click', () => {
    const target = button.dataset.target;
    document.querySelectorAll('.tab-panel').forEach(panel => {
      panel.classList.toggle('active', panel.id === target);
      panel.style.display = panel.id === target ? 'block' : 'none';
    });
    document.querySelectorAll('.nav-btn').forEach(nav => nav.classList.toggle('active', nav === button));
  });
});

if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => navigator.serviceWorker.register('./sw.js').catch(() => {}));
}

hydrateSettings();
renderEmptyAnalysis('Sélectionne une rencontre ou renseigne manuellement les statistiques disponibles.');
loadDailyMatches();
