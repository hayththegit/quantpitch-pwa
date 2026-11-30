let loadedMatches = [];
window.loadedMatches = loadedMatches;

function renderMatchOptions(leagueFilter = 'ALL') {
  const select = document.getElementById('auto-match-select');
  if (!select) return;
  const filtered = loadedMatches.map((match, index) => ({ ...match, index }))
    .filter(match => leagueFilter === 'ALL' || match.league === leagueFilter);
  select.innerHTML = '<option value="">— Sélectionner une rencontre (' + filtered.length + ') —</option>' +
    filtered.map(match =>
      '<option value="' + match.index + '">' +
      (match.kickoff_utc ? match.kickoff_utc.slice(0, 16).replace('T', ' ') + ' UTC · ' : '') +
      String(match.home || 'N/D') + ' vs ' + String(match.away || 'N/D') + '</option>'
    ).join('');
}

function sanitizeDescriptiveMatch(match) {
  const safe = { ...match };
  for (const key of ['pick', 'recommended_market', 'probabilities', 'prediction', 'predictions', 'signal']) {
    delete safe[key];
  }
  if (safe.details && typeof safe.details === 'object') {
    const details = { ...safe.details };
    delete details.pick;
    delete details.recommended_market;
    if (details.intel && typeof details.intel === 'object') {
      const intel = { ...details.intel };
      for (const key of ['league_rho', 'confidence', 'conf_label', 'elo_diff', 'home_adj_ppm', 'away_adj_ppm']) {
        delete intel[key];
      }
      details.intel = intel;
    }
    safe.details = details;
  }
  return safe;
}

async function loadDailyMatches() {
  const select = document.getElementById('auto-match-select');
  const leagueSelect = document.getElementById('league-filter-select');
  const status = document.getElementById('feed-status-label');
  try {
    const response = await fetch('./data/matches.json', { cache: 'no-cache' });
    if (!response.ok) throw new Error('Flux de rencontres indisponible');
    const payload = await response.json();
    loadedMatches = Array.isArray(payload.matches) ? payload.matches.filter(match => match && typeof match === 'object').map(sanitizeDescriptiveMatch) : [];
    window.loadedMatches = loadedMatches;
    status.textContent = 'Rencontres : ' + loadedMatches.length +
      (payload.updated_at ? ' · Mise à jour déclarée ' + payload.updated_at : '');
    const leagues = [...new Set(loadedMatches.map(match => match.league).filter(Boolean))].sort();
    leagueSelect.innerHTML = '<option value="ALL">Toutes les compétitions (' + loadedMatches.length + ')</option>' +
      leagues.map(league => '<option value="' + league + '">' + league + '</option>').join('');
    renderMatchOptions();
  } catch (error) {
    select.innerHTML = '<option value="">Flux indisponible</option>';
    status.textContent = 'Impossible de charger le calendrier : ' + error.message;
    loadedMatches = [];
    window.loadedMatches = loadedMatches;
  }
}

window.selectMatchById = function(matchId) {
  const index = loadedMatches.findIndex(match => String(match.id) === String(matchId));
  if (index < 0) return null;
  const select = document.getElementById('auto-match-select');
  if (!select) return null;
  if (![...select.options].some(option => option.value === String(index))) {
    const match = loadedMatches[index];
    const option = document.createElement('option');
    option.value = String(index);
    option.textContent = (match.kickoff_utc || '').slice(0, 16) + ' · ' + match.home + ' — ' + match.away;
    select.appendChild(option);
  }
  select.value = String(index);
  select.dispatchEvent(new Event('change', { bubbles: true }));
  document.getElementById('qp-match-details')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  return loadedMatches[index];
};

document.getElementById('league-filter-select').addEventListener('change', event => {
  renderMatchOptions(event.target.value);
  document.getElementById('auto-match-select')?.dispatchEvent(new Event('change', { bubbles: true }));
});

document.getElementById('auto-match-select').addEventListener('change', event => {
  const match = event.target.value === '' ? null : loadedMatches[Number(event.target.value)];
  window.dispatchEvent(new CustomEvent(match ? 'quantpitch:match-selected' : 'quantpitch:match-cleared', {
    detail: match || null
  }));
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

loadDailyMatches();