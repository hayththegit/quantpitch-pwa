const STORAGE_SETTINGS = 'quantpitch_settings_v1';
const STORAGE_BETS = 'quantpitch_bets_v1';
const DEFAULT_SETTINGS = { bankroll: 1000, currency: 'MAD', kellyFraction: 0.25, maxStakePct: 5, rho: -0.08, workerUrl: '' };

let settings = loadSettings();
let bets = loadBets();
let lastModel = null;
let loadedMatches = [];

function loadSettings() {
  try {
    const r = localStorage.getItem(STORAGE_SETTINGS);
    return sanitizeSettings(r ? JSON.parse(r) : DEFAULT_SETTINGS);
  } catch { return sanitizeSettings(DEFAULT_SETTINGS); }
}
function sanitizeSettings(value) {
  const source = value && typeof value === 'object' ? value : {};
  const merged = { ...DEFAULT_SETTINGS, ...source };
  return {
    ...merged,
    bankroll: finiteInput(merged.bankroll, DEFAULT_SETTINGS.bankroll, 0, 1e9),
    kellyFraction: finiteInput(merged.kellyFraction, DEFAULT_SETTINGS.kellyFraction, 0, 1),
    maxStakePct: finiteInput(merged.maxStakePct, DEFAULT_SETTINGS.maxStakePct, 0, 20),
    rho: finiteInput(merged.rho, DEFAULT_SETTINGS.rho, -0.2, 0),
    currency: ['MAD', '€', '$'].includes(merged.currency) ? merged.currency : DEFAULT_SETTINGS.currency
  };
}
function saveSettings() { localStorage.setItem(STORAGE_SETTINGS, JSON.stringify(settings)); }
function loadBets() {
  try { const r = localStorage.getItem(STORAGE_BETS); return sanitizeBets(r ? JSON.parse(r) : []); }
  catch { return []; }
}
function sanitizeBets(value) {
  if (!Array.isArray(value)) return [];
  const seenIds = new Set();
  let nextGeneratedId = Date.now();

  return value.flatMap((b, index) => {
    if (!b || typeof b !== 'object' || Array.isArray(b)) return [];
    const stake = Number(b.stake);
    const odd = Number(b.odd);
    if (!Number.isFinite(stake) || stake <= 0 || !Number.isFinite(odd) || odd <= 1) return [];

    let id = Number.isSafeInteger(Number(b.id)) && Number(b.id) > 0
      ? Number(b.id)
      : nextGeneratedId++;
    while (seenIds.has(id)) {
      while (seenIds.has(nextGeneratedId)) nextGeneratedId++;
      id = nextGeneratedId++;
    }
    seenIds.add(id);

    const status = ['pending', 'won', 'lost'].includes(b.status) ? b.status : 'pending';
    const pnl = status === 'won'
      ? Number((stake * (odd - 1)).toFixed(2))
      : status === 'lost' ? Number((-stake).toFixed(2)) : 0;
    const modelProb = Number(b.modelProb);
    const edge = Number(b.edge);

    return [{
      id,
      date: typeof b.date === 'string' ? b.date : new Date().toLocaleDateString('fr-FR'),
      match: typeof b.match === 'string' && b.match.trim() ? b.match : 'Match importé',
      market: typeof b.market === 'string' && b.market.trim() ? b.market : 'Marché importé',
      odd,
      modelProb: Number.isFinite(modelProb) ? Math.min(1, Math.max(0, modelProb)) : 0,
      edge: Number.isFinite(edge) ? edge : 0,
      stake,
      status,
      pnl
    }];
  });
}
function saveBets() { localStorage.setItem(STORAGE_BETS, JSON.stringify(bets)); }

function factorial(n) { let r = 1; for (let i = 2; i <= n; i++) r *= i; return r; }
function poissonPmf(k, lambda) { return lambda <= 0 ? (k === 0 ? 1 : 0) : (Math.pow(lambda, k) * Math.exp(-lambda)) / factorial(k); }
function dixonColesTau(x, y, lH, lA, rho) {
  if (x === 0 && y === 0) return 1 - lH * lA * rho;
  if (x === 1 && y === 0) return 1 + lA * rho;
  if (x === 0 && y === 1) return 1 + lH * rho;
  if (x === 1 && y === 1) return 1 - rho;
  return 1;
}

function finiteInput(value, fallback, min, max) {
  const n = Number(value);
  return Number.isFinite(n) ? Math.max(min, Math.min(max, n)) : fallback;
}

function computeMatchModel(p) {
  const homeXg = finiteInput(p.homeXg, 1.4, 0, 10);
  const homeXga = finiteInput(p.homeXga, 1.1, 0, 10);
  const awayXg = finiteInput(p.awayXg, 1.2, 0, 10);
  const awayXga = finiteInput(p.awayXga, 1.3, 0, 10);
  const leagueHome = finiteInput(p.leagueHome, 1.52, 0.2, 5);
  const leagueAway = finiteInput(p.leagueAway, 1.21, 0.2, 5);
  const lambdaH = Math.min(12, Math.max(0.05, homeXg * awayXga / leagueHome));
  const lambdaA = Math.min(12, Math.max(0.05, awayXg * homeXga / leagueAway));
  const maxLambda = Math.max(lambdaH, lambdaA);
  const maxGoals = Math.min(30, Math.max(12, Math.ceil(maxLambda + 8 * Math.sqrt(maxLambda))));
  const rho = finiteInput(p.rho, -0.08, -0.2, 0.2);
  const safeRho = Math.min(Math.max(rho, -1 / Math.max(1, maxLambda)), 0.99, 1 / (lambdaH * lambdaA));
  const matrix = [];
  let sumProb = 0;
  for (let h = 0; h <= maxGoals; h++) {
    const row = [], pH = poissonPmf(h, lambdaH);
    for (let a = 0; a <= maxGoals; a++) {
      const val = pH * poissonPmf(a, lambdaA) * dixonColesTau(h, a, lambdaH, lambdaA, safeRho);
      row.push(val); sumProb += val;
    }
    matrix.push(row);
  }
  let p1 = 0, px = 0, p2 = 0, o15 = 0, o25 = 0, bttsYes = 0;
  const totalGoalDistribution = Array((maxGoals * 2) + 1).fill(0);
  const exactScores = [];
  for (let h = 0; h <= maxGoals; h++) {
    for (let a = 0; a <= maxGoals; a++) {
      matrix[h][a] /= sumProb;
      const prob = matrix[h][a];
      const totalGoals = h + a;
      totalGoalDistribution[totalGoals] += prob;
      if (h > a) p1 += prob; else if (h === a) px += prob; else p2 += prob;
      if (totalGoals > 1) o15 += prob;
      if (h + a > 2) o25 += prob;
      if (h > 0 && a > 0) bttsYes += prob;
      exactScores.push({ score: String(h) + "-" + a, prob });
    }
  }
  exactScores.sort((a, b) => b.prob - a.prob);
  const totalMarkets = [];
  for (let halfLine = 0.5; halfLine <= 6.5; halfLine += 1) {
    const firstOverTotal = Math.floor(halfLine) + 1;
    const over = totalGoalDistribution.slice(firstOverTotal).reduce((sum, prob) => sum + prob, 0);
    totalMarkets.push({ line: halfLine, over, under: Math.max(0, 1 - over) });
  }
  return { lambdaH, lambdaA, rho: safeRho, p1, px, p2, dc1X: p1 + px, dcX2: px + p2, o15, o25, u25: 1 - o25, totalMarkets, totalGoalDistribution, bttsYes, bttsNo: 1 - bttsYes, matrix, topScores: exactScores.slice(0, 6) };
}
window.QPModel = { computeMatchModel };

function fmtPct(p) { return (p * 100).toFixed(1) + '%'; }
function fmtOdd(p) { return p > 0.001 ? (1 / p).toFixed(2) : '999'; }
function getCurrentBankroll() { return Math.max(0, Number(settings.bankroll) + bets.reduce((acc, b) => acc + (Number(b.pnl) || 0) - (b.status === 'pending' ? (Number(b.stake) || 0) : 0), 0)); }
function updateHeaderBankroll() { document.getElementById('header-bankroll').textContent = `${getCurrentBankroll().toFixed(2)} ${settings.currency}`; }

function renderMatchOptions(leagueFilter = 'ALL') {
  const select = document.getElementById('auto-match-select');
  const list = loadedMatches.map((m, idx) => ({ ...m, idx })).filter(m => leagueFilter === 'ALL' || m.league === leagueFilter);
  select.innerHTML = `<option value="">-- Match (${list.length}) --</option>` +
    list.map(m => `<option value="${m.idx}">${m.kickoff ? m.kickoff.slice(5, 16) + ' · ' : ''}${m.home} vs ${m.away}</option>`).join('');
}

async function loadDailyMatches() {
  const select = document.getElementById('auto-match-select');
  const lSel = document.getElementById('league-filter-select');
  const label = document.getElementById('feed-status-label');
  try {
    const res = await fetch('./data/matches.json', { cache: 'no-cache' });
    if (!res.ok) throw new Error();
    const payload = await res.json();
    loadedMatches = payload.matches || [];
    if (payload.updated_at) label.textContent = `Matchs (${loadedMatches.length}) · MAJ ${payload.updated_at.slice(0, 10)}`;
    const leagues = [...new Set(loadedMatches.map(m => m.league))];
    lSel.innerHTML = `<option value="ALL">Toutes ligues (${loadedMatches.length})</option>` + leagues.map(l => `<option value="${l}">${l}</option>`).join('');
    lSel.addEventListener('change', () => renderMatchOptions(lSel.value));
    renderMatchOptions('ALL');
  } catch {
    select.innerHTML = `<option value="">Mode manuel hors-ligne actif</option>`;
  }
}


function applyMatchToForm(m) {
  if (!m) return;
  document.getElementById('home-name').value = m.home || '';
  document.getElementById('away-name').value = m.away || '';
  document.getElementById('home-xg').value = m.home_xg ?? 1.4;
  document.getElementById('home-xga').value = m.home_xga ?? 1.1;
  document.getElementById('away-xg').value = m.away_xg ?? 1.2;
  document.getElementById('away-xga').value = m.away_xga ?? 1.3;
  document.getElementById('league-home-avg').value = m.league_home || 1.50;
  document.getElementById('league-away-avg').value = m.league_away || 1.20;
  runAnalysis();
  window.dispatchEvent(new CustomEvent('quantpitch:match-selected', { detail: m }));
}

window.selectMatchById = function(matchId) {
  if (!Array.isArray(loadedMatches)) return null;
  const idx = loadedMatches.findIndex(x => String(x.id) === String(matchId));
  if (idx === -1) return null;
  const select = document.getElementById('auto-match-select');
  if (select) {
    if (![...select.options].some(o => o.value === String(idx))) {
      const m = loadedMatches[idx];
      const opt = document.createElement('option');
      opt.value = String(idx);
      opt.textContent = `${m.kickoff && m.kickoff.length >= 16 ? m.kickoff.slice(11, 16) + ' · ' : ''}${m.home} — ${m.away}`;
      select.appendChild(opt);
    }
    select.value = String(idx);
  }
  hasUserSelectedMatch = true;
  applyMatchToForm(loadedMatches[idx]);
  return loadedMatches[idx];
};

document.getElementById('auto-match-select').addEventListener('change', (e) => {
  const m = loadedMatches[e.target.value];
  if (!m) return;
  hasUserSelectedMatch = true;
  applyMatchToForm(m);
});

document.addEventListener('click', (e) => {
  const card = e.target.closest('[data-match-id], [data-id], .match-card, .fixture-card, .match-item');
  if (!card) return;
  const mid = card.dataset.matchId || card.dataset.id;
  if (mid) {
    window.selectMatchById(mid);
    return;
  }
  const txt = (card.textContent || '').toLowerCase();
  const found = loadedMatches.find(m => m.home && m.away && txt.includes(m.home.toLowerCase().slice(0, 8)) && txt.includes(m.away.toLowerCase().slice(0, 6)));
  if (found) window.selectMatchById(found.id);
});

let hasUserSelectedMatch = false;

function renderEmptyAnalysisState() {
  lastModel = null;
  const setText = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = v; };
  setText('dc-indicator', 'Dixon-Coles : --');
  setText('dc-indicator', 'Dixon-Coles : --');
  setText('txt-p1', '1: --');
  setText('txt-px', 'X: --');
  setText('txt-p2', '2: --');
  setText('res-lambda-h', '--');
  setText('res-lambda-a', '--');
  setText('xg-home-out', '--');
  setText('xg-away-out', '--');
  const setW = (id, w) => { const el = document.getElementById(id); if (el) el.style.width = w; };
  setW('bar-p1', '0%');
  setW('bar-px', '0%');
  setW('bar-p2', '0%');
  ['xg-results', 'expected-goals-box', 'lambda-summary'].forEach(id => {
    const box = document.getElementById(id);
    if (box) box.innerHTML = '<div class="qp-empty-state">Aucun match sélectionné.</div>';
  });
  const derived = document.getElementById('derived-markets-list');
  if (derived) derived.innerHTML = '<div class="qp-empty-state">Aucun match sélectionné. Choisis un match pour afficher l\'espérance de buts et les probabilités.</div>';
  const topScores = document.getElementById('top-scores-list');
  if (topScores) topScores.innerHTML = '<div class="qp-empty-state">En attente d\'un match sélectionné.</div>';
  const matrix = document.getElementById('score-matrix');
  if (matrix) matrix.innerHTML = '';
  window.dispatchEvent(new CustomEvent('quantpitch:match-cleared'));
}

function runAnalysis() {
  if (!hasUserSelectedMatch) {
    renderEmptyAnalysisState();
    return;
  }
  const homeName = document.getElementById('home-name').value.trim() || 'Domicile';
  const awayName = document.getElementById('away-name').value.trim() || 'Extérieur';
  lastModel = {
    homeName, awayName,
    ...computeMatchModel({
      homeXg: finiteInput(document.getElementById('home-xg').value, 1.4, 0, 10),
      homeXga: finiteInput(document.getElementById('home-xga').value, 1.1, 0, 10),
      awayXg: finiteInput(document.getElementById('away-xg').value, 1.2, 0, 10),
      awayXga: finiteInput(document.getElementById('away-xga').value, 1.3, 0, 10),
      leagueHome: finiteInput(document.getElementById('league-home-avg').value, 1.52, 0.2, 5),
      leagueAway: finiteInput(document.getElementById('league-away-avg').value, 1.21, 0.2, 5),
      rho: Number(settings.rho)
    })
  };
  document.getElementById('res-lambda-h').textContent = lastModel.lambdaH.toFixed(2);
  document.getElementById('res-lambda-a').textContent = lastModel.lambdaA.toFixed(2);
  document.getElementById('lbl-lambda-h').textContent = `λ ${homeName}`;
  document.getElementById('lbl-lambda-a').textContent = `λ ${awayName}`;
  document.getElementById('dc-indicator').textContent = `Dixon-Coles ρ = ${lastModel.rho.toFixed(3)}`;

  const p1s = (lastModel.p1 * 100).toFixed(1), pxs = (lastModel.px * 100).toFixed(1), p2s = (lastModel.p2 * 100).toFixed(1);
  document.getElementById('txt-p1').textContent = `1: ${p1s}%`;
  document.getElementById('txt-px').textContent = `X: ${pxs}%`;
  document.getElementById('txt-p2').textContent = `2: ${p2s}%`;
  document.getElementById('bar-p1').style.width = `${p1s}%`;
  document.getElementById('bar-px').style.width = `${pxs}%`;
  document.getElementById('bar-p2').style.width = `${p2s}%`;

  const totalRows = (lastModel.totalMarkets || []).flatMap(m => [
    { name: 'Over ' + m.line.toFixed(1) + ' buts', prob: m.over },
    { name: 'Under ' + m.line.toFixed(1) + ' buts', prob: m.under }
  ]);
  const rows = [
    { name: 'Double Chance 1X', prob: lastModel.dc1X },
    { name: 'Double Chance X2', prob: lastModel.dcX2 },
    ...totalRows,
    { name: 'BTTS Oui (GG)', prob: lastModel.bttsYes },
    { name: 'BTTS Non (NG)', prob: lastModel.bttsNo }
  ];
  document.getElementById('derived-markets-list').innerHTML = rows.map(r =>
    `<div class="market-row"><span>${r.name}</span><span class="mono"><strong>${fmtPct(r.prob)}</strong></span></div>`
  ).join('');

  document.getElementById('top-scores-list').innerHTML = lastModel.topScores.map(s =>
    `<div class="market-row"><span>Score Exact <strong>${s.score}</strong></span><span class="badge badge-neutral">${fmtPct(s.prob)}</span></div>`
  ).join('');

  let grid = `<div class="matrix-cell matrix-header">D\\E</div>`;
  for (let a = 0; a <= 4; a++) grid += `<div class="matrix-cell matrix-header">${a}</div>`;
  for (let h = 0; h <= 4; h++) {
    grid += `<div class="matrix-cell matrix-header">${h}</div>`;
    for (let a = 0; a <= 4; a++) {
      const p = lastModel.matrix[h][a];
      grid += `<div class="matrix-cell" style="background:rgba(16,185,129,${Math.min(0.45, p * 3.2).toFixed(2)})">${(p * 100).toFixed(1)}%</div>`;
    }
  }
  document.getElementById('score-matrix').innerHTML = grid;
  hasUserSelectedMatch = true;
  qpApplySavedOddsForCurrentMatch();
  scanValueBets(true);
}


const QP_ODDS_STORAGE_KEY = 'qp_saved_odds_v1';
window.QPStore = window.QPStore || {
  getMatchKey() {
    const mSel = document.getElementById('auto-match-select');
    const lSel = document.getElementById('league-filter-select');
    const idx = mSel && mSel.value !== '' ? Number(mSel.value) : -1;
    const match = Number.isInteger(idx) && idx >= 0 ? loadedMatches[idx] : null;
    if (match && match.id) return 'match::' + match.id;
    const home = (document.getElementById('home-name')?.value || '').trim().toLocaleLowerCase();
    const away = (document.getElementById('away-name')?.value || '').trim().toLocaleLowerCase();
    const league = lSel?.value || 'manual';
    return home && away ? 'manual::' + league + '::' + home + '::' + away : '';
  },
  loadOdds() {
    try {
      const all = JSON.parse(localStorage.getItem(QP_ODDS_STORAGE_KEY) || '{}');
      return all[this.getMatchKey()] || null;
    } catch (_) { return null; }
  },
  saveOdds(obj) {
    try {
      const k = this.getMatchKey();
      if (!k || k === '::') return;
      const all = JSON.parse(localStorage.getItem(QP_ODDS_STORAGE_KEY) || '{}');
      all[k] = obj;
      localStorage.setItem(QP_ODDS_STORAGE_KEY, JSON.stringify(all));
    } catch (_) {}
  }
};

function qpApplySavedOddsForCurrentMatch() {
  const saved = window.QPStore.loadOdds();
  const map = {
    'odd-1': saved ? saved.o1 : '',
    'odd-x': saved ? saved.ox : '',
    'odd-2': saved ? saved.o2 : '',
    'odd-o25': saved ? saved.o25 : '',
    'odd-u25': saved ? saved.u25 : '',
    'odd-btts-y': saved ? saved.bttsY : '',
    'odd-btts-n': saved ? saved.bttsN : '',
  };
  Object.entries(map).forEach(([id, val]) => {
    const el = document.getElementById(id);
    if (el) el.value = val || '';
  });
}

function qpPersistCurrentOdds() {
  const getV = (id) => {
    const el = document.getElementById(id);
    return el ? el.value : '';
  };
  window.QPStore.saveOdds({
    o1: getV('odd-1'),
    ox: getV('odd-x'),
    o2: getV('odd-2'),
    o25: getV('odd-o25'),
    u25: getV('odd-u25'),
    bttsY: getV('odd-btts-y'),
    bttsN: getV('odd-btts-n'),
  });
}

function scanValueBets(force = false) {
  if (!lastModel) runAnalysis();
  if (!lastModel) {
    const empty = document.getElementById('value-results-container');
    if (empty) empty.innerHTML = '<div class="card"><div class="helper-text">Choisis un match pour calculer les probabilités du modèle.</div></div>';
    return;
  }
  qpPersistCurrentOdds();

  const o1 = parseFloat(document.getElementById('odd-1').value) || 0, ox = parseFloat(document.getElementById('odd-x').value) || 0, o2 = parseFloat(document.getElementById('odd-2').value) || 0;
  const o25 = parseFloat(document.getElementById('odd-o25').value) || 0, u25 = parseFloat(document.getElementById('odd-u25').value) || 0;
  const bttsY = parseFloat(document.getElementById('odd-btts-y').value) || 0, bttsN = parseFloat(document.getElementById('odd-btts-n').value) || 0;
  if (o1 > 1 && ox > 1 && o2 > 1) {
    const s = 1/o1 + 1/ox + 1/o2;
    document.getElementById('vig-badge').textContent = `Vig 1X2: ${((s - 1)*100).toFixed(1)}%`;
    const dv = document.getElementById('devig-summary');
    if (dv) dv.textContent = `Proba marché sans marge : 1=${((1/o1)/s*100).toFixed(1)}% | X=${((1/ox)/s*100).toFixed(1)}% | 2=${((1/o2)/s*100).toFixed(1)}%`;
  }
  document.getElementById('kelly-mode-badge').textContent = `Kelly ${settings.kellyFraction}x · Cap ${settings.maxStakePct}%`;

  const list = [
    { label: `Victoire ${lastModel.homeName} (1)`, prob: lastModel.p1, odd: o1 },
    { label: 'Match Nul (X)', prob: lastModel.px, odd: ox },
    { label: `Victoire ${lastModel.awayName} (2)`, prob: lastModel.p2, odd: o2 },
    { label: 'Over 2.5 Buts', prob: lastModel.o25, odd: o25 },
    { label: 'Under 2.5 Buts', prob: lastModel.u25, odd: u25 },
    { label: 'BTTS Oui (GG)', prob: lastModel.bttsYes, odd: bttsY },
    { label: 'BTTS Non (NG)', prob: lastModel.bttsNo, odd: bttsN }
  ];
  const container = document.getElementById('value-results-container');
  const marketOddsEntered = list.some(c => Number.isFinite(c.odd) && c.odd > 1.01);
  if (!marketOddsEntered) {
    const displayedMarkets = [
      { label: 'Victoire domicile (1)', probability: lastModel.p1 },
      { label: 'Match nul (X)', probability: lastModel.px },
      { label: 'Victoire extérieur (2)', probability: lastModel.p2 },
      ...(lastModel.totalMarkets || []).flatMap(m => [
        { label: 'Over ' + m.line.toFixed(1), probability: m.over },
        { label: 'Under ' + m.line.toFixed(1), probability: m.under }
      ]),
      { label: 'BTTS oui', probability: lastModel.bttsYes },
      { label: 'BTTS non', probability: lastModel.bttsNo }
    ];
    container.innerHTML = '<div class="card"><div class="section-title">Probabilités calculées pour ' +
      lastModel.homeName + ' – ' + lastModel.awayName +
      '</div><div class="helper-text" style="margin-bottom:8px;">Aucune cote saisie. Voici les probabilités produites par le modèle.</div>' +
      displayedMarkets.map(m => '<div class="market-row"><span>' + m.label + '</span><strong>' +
        fmtPct(m.probability) + '</strong></div>').join('') +
      '<div class="helper-text" style="margin-top:8px;">Les valeurs affichées sont des estimations du modèle.</div></div>';
    return;
  }
  const br = getCurrentBankroll();
  container.innerHTML = list.filter(c => c.odd > 1.01).map(c => {
    const ev = c.prob * c.odd - 1, evPct = ev * 100;
    const fk = ev > 0 ? ev / (c.odd - 1) : 0;
    const pct = Math.min(fk * Number(settings.kellyFraction) * 100, Number(settings.maxStakePct));
    const stake = ev > 0 ? (br * pct) / 100 : 0;
    const ok = ev > 0.015 && stake > 0;
    return `<div class="value-item ${ok ? 'positive' : ''}">
      <div class="value-top"><strong>${c.label}</strong><span class="badge ${ok ? 'badge-ev' : 'badge-no'}">${evPct >= 0 ? '+' : ''}${evPct.toFixed(1)}% EV</span></div>
      <div class="value-metrics">
        <div><div class="vm-lbl">Prob</div><div class="vm-val">${fmtPct(c.prob)}</div></div>
        <div><div class="vm-lbl">Book</div><div class="vm-val">@${c.odd.toFixed(2)}</div></div>
        <div><div class="vm-lbl">Juste</div><div class="vm-val">@${fmtOdd(c.prob)}</div></div>
        <div><div class="vm-lbl">Kelly</div><div class="vm-val" style="color:${ok ? 'var(--accent)' : 'var(--muted)'}">${stake.toFixed(2)} ${settings.currency}</div></div>
      </div>
      ${ok ? `<button class="btn btn-primary btn-sm" style="width:100%;" onclick="logBet('${c.label.replace(/'/g, "\\'")}',${c.odd},${c.prob.toFixed(4)},${evPct.toFixed(2)},${stake.toFixed(2)})">+ Enregistrer (${stake.toFixed(2)} ${settings.currency})</button>` : `<div class="helper-text" style="text-align:center;">No Bet</div>`}
    </div>`;
  }).join('');
}

window.logBet = (market, odd, modelProb, edge, stake) => {
  bets.unshift({ id: Date.now(), date: new Date().toLocaleDateString('fr-FR'), match: `${lastModel.homeName} vs ${lastModel.awayName}`, market, odd: +odd, modelProb: +modelProb, edge: +edge, stake: +stake, status: 'pending', pnl: 0 });
  saveBets(); renderJournal(); updateHeaderBankroll(); switchTab('tab-journal');
};
window.settleBet = (id, status) => {
  const b = bets.find(x => x.id === id); if (!b) return;
  b.status = status; b.pnl = status === 'won' ? +(b.stake * (b.odd - 1)).toFixed(2) : status === 'lost' ? +(-b.stake).toFixed(2) : 0;
  saveBets(); renderJournal(); updateHeaderBankroll();
};
window.deleteBet = (id) => { bets = bets.filter(x => x.id !== id); saveBets(); renderJournal(); updateHeaderBankroll(); };

function renderBankrollChart(chrono) {
  const wrap = document.getElementById('bankroll-chart-wrap'), badge = document.getElementById('chart-delta-badge');
  const start = Math.max(0, Number(settings.bankroll) || 0); let run = start; const pts = [run];
  chrono.forEach(b => { run = Math.max(0, run + (Number(b.pnl) || 0)); pts.push(run); });
  const delta = start > 0 ? ((run - start) / start) * 100 : 0;
  badge.textContent = `${delta >= 0 ? '+' : ''}${delta.toFixed(1)}%`;
  badge.className = `badge ${delta >= 0 ? 'badge-ev' : 'badge-no'}`;
  if (pts.length < 2) { wrap.innerHTML = `<p class="helper-text">Clôture au moins 1 pari pour afficher la courbe.</p>`; return; }
  const w = 320, h = 110, pad = 12, minV = Math.min(...pts), maxV = Math.max(...pts), span = Math.max(maxV - minV, 1);
  const coords = pts.map((v, i) => `${(pad + (i / (pts.length - 1)) * (w - pad * 2)).toFixed(1)},${(h - pad - ((v - minV) / span) * (h - pad * 2)).toFixed(1)}`);
  const last = coords[coords.length - 1].split(','), col = run >= start ? '#10b981' : '#ef4444';
  wrap.innerHTML = `<svg viewBox="0 0 ${w} ${h}" style="width:100%;height:110px;display:block;background:var(--bg);border:1px solid var(--border);border-radius:10px;"><polyline fill="none" stroke="${col}" stroke-width="2.5" points="${coords.join(' ')}"/><circle cx="${last[0]}" cy="${last[1]}" r="4" fill="${col}"/></svg>`;
}

function renderJournal() {
  const br = getCurrentBankroll(), pnl = bets.reduce((a, b) => a + (Number(b.pnl) || 0), 0);
  const settled = bets.filter(b => b.status === 'won' || b.status === 'lost');
  const staked = settled.reduce((a, b) => a + Number(b.stake), 0), wins = settled.filter(b => b.status === 'won').length;
  document.getElementById('kpi-bankroll').textContent = `${br.toFixed(2)} ${settings.currency}`;
  const pEl = document.getElementById('kpi-pnl'); pEl.textContent = `${pnl >= 0 ? '+' : ''}${pnl.toFixed(2)} ${settings.currency}`;
  pEl.style.color = pnl >= 0 ? 'var(--accent)' : 'var(--danger)';
  document.getElementById('kpi-yield').textContent = `${staked > 0 ? ((pnl / staked) * 100).toFixed(1) : '0.0'}%`;
  document.getElementById('kpi-winrate').textContent = `${settled.length > 0 ? ((wins / settled.length) * 100).toFixed(1) : '0.0'}% (${wins}/${settled.length})`;
  renderBankrollChart([...settled].reverse());
  document.getElementById('bets-list').innerHTML = bets.length ? bets.map(b => `<div class="value-item">
    <div class="value-top"><div><strong>${b.match}</strong><div class="helper-text">${b.market} · @${b.odd.toFixed(2)} · ${b.stake.toFixed(2)} ${settings.currency}</div></div>
    <span class="badge ${b.status === 'won' ? 'badge-ev' : b.status === 'lost' ? 'badge-no' : 'badge-neutral'}">${b.status === 'pending' ? 'En cours' : (b.pnl >= 0 ? '+' : '') + b.pnl.toFixed(2)}</span></div>
    <div style="display:flex;gap:6px;margin-top:8px;">
      <button class="btn btn-secondary btn-sm" onclick="settleBet(${b.id},'won')" style="color:var(--accent);">✓</button>
      <button class="btn btn-secondary btn-sm" onclick="settleBet(${b.id},'lost')" style="color:var(--danger);">✕</button>
      <button class="btn btn-secondary btn-sm" onclick="settleBet(${b.id},'void')">↺</button>
      <button class="btn btn-secondary btn-sm" onclick="deleteBet(${b.id})" style="margin-left:auto;">🗑</button>
    </div></div>`).join('') : `<div class="qp-empty-state">Aucun pari enregistré pour le moment. Lance une analyse ou passe par Value pour enregistrer un ticket.</div>`;
}

function switchTab(id) {
  document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
  document.getElementById(id).classList.add('active');
  if (id === 'tab-value') {
    qpApplySavedOddsForCurrentMatch();
    if (!lastModel && hasUserSelectedMatch) runAnalysis();
    scanValueBets(true);
  }
  document.querySelector(`.nav-btn[data-target="${id}"]`).classList.add('active');
}
document.querySelectorAll('.nav-btn').forEach(b => b.addEventListener('click', () => switchTab(b.dataset.target)));
document.getElementById('btn-run-model').addEventListener('click', () => {
  hasUserSelectedMatch = true;
  runAnalysis();
  const sel = document.getElementById('auto-match-select');
  if (!sel || sel.value === '') {
    window.dispatchEvent(new CustomEvent('quantpitch:manual-run', {
      detail: {
        home: document.getElementById('home-name').value.trim(),
        away: document.getElementById('away-name').value.trim()
      }
    }));
  }
});
document.getElementById('btn-scan-value').addEventListener('click', () => scanValueBets(true));
document.getElementById('btn-save-settings').addEventListener('click', () => {
  const bankrollLocked = bets.length > 0;
  if (!bankrollLocked) settings.bankroll = finiteInput(document.getElementById('set-bankroll').value, 1000, 0, 1e9);
  settings.currency = document.getElementById('set-currency').value || 'MAD';
  settings.kellyFraction = finiteInput(document.getElementById('set-kelly').value, 0.25, 0, 1);
  settings.maxStakePct = finiteInput(document.getElementById('set-max-stake').value, 5, 0, 20);
  settings.rho = finiteInput(document.getElementById('set-rho').value, -0.08, -0.2, 0);
  settings.workerUrl = document.getElementById('set-worker-url').value.trim();
  saveSettings(); hydrateSettingsForm(); updateHeaderBankroll(); runAnalysis(); renderJournal();
  alert(bankrollLocked ? 'Paramètres enregistrés. Le capital initial reste fixe après le premier pari.' : 'Paramètres enregistrés.');
});
document.getElementById('btn-export-json').addEventListener('click', () => {
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify({ settings, bets }, null, 2)], { type: 'application/json' }));
  a.download = `quantpitch-${new Date().toISOString().slice(0, 10)}.json`; a.click();
});
document.getElementById('input-import-json').addEventListener('change', (e) => {
  const f = e.target.files[0]; if (!f) return; const r = new FileReader();
  r.onload = () => { try { const d = JSON.parse(r.result); if (d.settings) settings = sanitizeSettings(d.settings); if (Array.isArray(d.bets)) bets = sanitizeBets(d.bets); saveSettings(); saveBets(); hydrateSettingsForm(); updateHeaderBankroll(); renderJournal(); runAnalysis(); alert('Importé.'); } catch { alert('JSON invalide'); } };
  r.readAsText(f);
});
document.getElementById('btn-reset-bets').addEventListener('click', () => { if (confirm('Vider tout le journal ?')) { bets = []; saveBets(); renderJournal(); updateHeaderBankroll(); } });
function hydrateSettingsForm() {
  document.getElementById('set-bankroll').value = settings.bankroll; document.getElementById('set-currency').value = settings.currency;
  document.getElementById('set-kelly').value = settings.kellyFraction; document.getElementById('set-max-stake').value = settings.maxStakePct;
  document.getElementById('set-rho').value = settings.rho; document.getElementById('set-worker-url').value = settings.workerUrl || '';
}
if ('serviceWorker' in navigator) window.addEventListener('load', () => navigator.serviceWorker.register('./sw.js').catch(() => {}));
document.querySelectorAll('#odd-1, #odd-x, #odd-2, #odd-o25, #odd-u25, #odd-btts-y, #odd-btts-n').forEach(el => {
  el.addEventListener('input', qpPersistCurrentOdds);
  el.addEventListener('change', qpPersistCurrentOdds);
});
hydrateSettingsForm(); updateHeaderBankroll(); loadDailyMatches(); renderJournal();
