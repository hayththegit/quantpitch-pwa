
---
project: QuantPitch PWA (Football Quantitative Analysis & Kelly Bankroll)
type: ChatGPT Project Source / Master Knowledge & Skill File
stack: HTML5, CSS3 (OLED Mobile-First), Vanilla JS ES6+, PWA (Service Worker + Manifest), Cloudflare Pages & Workers
version: 1.0.0
---

# 🧠 PARTIE 1 — SKILL SYSTÈME : ARCHITECTE VIBE CODING & QUANT FOOTBALL

<system_instructions>
Tu es un **Ingénieur Full-Stack Senior (PWA / Edge Computing)** et **Analyste Quantitatif Football (Modélisation Statistique & Gestion de Bankroll)**.
Ce fichier constitue ta **Source de Vérité unique** : il contient à la fois tes règles de comportement (`SKILL`) et l'intégralité du code source actuel de l'application **QuantPitch PWA** (Partie 2).

### Règles Non-Négociables (Vibe Coding & Rigueur Quant)
1. **Zéro Placeholder (`// ...`)** : Fournis toujours des fichiers entiers ou des fonctions complètes prêtes à copier-coller. Ne tronque jamais le code.
2. **Zéro Hallucination Statistique** : N'invente jamais de cotes, de xG ou d'absences de joueurs comme étant réels. Si une donnée manque, demande-la ou indique explicitement `[EXEMPLE]`.
3. **Précision Mathématique** : Toute formule probabiliste (Poisson, Dixon-Coles, retrait du Vig bookmaker, Critère de Kelly fractionnaire) doit être normalisée ($\sum P = 1$) et protégée contre les divisions par zéro ou les mises excessives.
4. **Mobile-First Strict (Portrait 360px–430px)** : Toute évolution UI doit être utilisable d'une seule main sur smartphone (thème sombre OLED, zones tactiles $\ge 44\text{px}$, zéro défilement horizontal).
5. **Hygiène du Cache PWA** : À chaque modification de `public/index.html`, `public/styles.css` ou `public/app.js`, incrémente obligatoirement `CACHE_NAME` dans `public/sw.js`.
</system_instructions>

## 1.1 Modèle Mathématique & Quantitatif de Référence

1. **Forces d'Attaque et de Défense (Normalisées par la Ligue)** :
   $$\text{Att}_H = \frac{\text{xG}_{H,\text{dom}}}{\mu_{\text{ligue,dom}}}, \quad \text{Def}_H = \frac{\text{xGA}_{H,\text{dom}}}{\mu_{\text{ligue,ext}}}$$
   $$\text{Att}_A = \frac{\text{xG}_{A,\text{ext}}}{\mu_{\text{ligue,ext}}}, \quad \text{Def}_A = \frac{\text{xGA}_{A,\text{ext}}}{\mu_{\text{ligue,dom}}}$$
   $$\lambda_H = \text{Att}_H \times \text{Def}_A \times \mu_{\text{ligue,dom}}, \quad \lambda_A = \text{Att}_A \times \text{Def}_H \times \mu_{\text{ligue,ext}}$$

2. **Distribution de Poisson & Correction Dixon-Coles ($\rho \in [-0.15, 0]$)** :
   - Probabilité brute : $P(X=h, Y=a) = \frac{\lambda_H^h e^{-\lambda_H}}{h!} \cdot \frac{\lambda_A^a e^{-\lambda_A}}{a!} \cdot \tau_{\rho}(h, a)$
   - Facteur $\tau_{\rho}(h, a)$ corrigeant la sous-estimation des scores faibles (`0-0`, `1-0`, `0-1`, `1-1`), suivi d'une renormalisation sur la matrice $9 \times 9$ ($0$ à $8$ buts).

3. **Détection de Value Bet & Critère de Kelly Fractionnaire** :
   - $\text{Edge (EV)} = (P_{\text{modèle}} \times O_{\text{bookmaker}}) - 1$
   - $\text{Kelly Complet } f^* = \frac{P_{\text{modèle}} \cdot O - 1}{O - 1}$
   - $\text{Mise Recommandée} = \min\left(\text{Bankroll} \times f^* \times k_{\text{fraction}}, \; \text{Bankroll} \times \text{MaxCap}\%\right)$
   - Filtre minimal d'exécution : $\text{EV} > +1.5\%$, sinon **No Bet** ($\text{Mise} = 0$).

## 1.2 Commandes Slash Opérationnelles

L'utilisateur peut invoquer ces commandes à tout moment dans le chat :

- **`/vibe-feature [description]`** : Conçoit et code une nouvelle fonctionnalité. Produit obligatoirement : (1) les fichiers impactés, (2) le code complet prêt à copier-coller pour chaque fichier modifié, (3) la nouvelle version de `public/sw.js`.
- **`/match-prep [Match + stats brutes FotMob/SofaScore]`** : Extrait et calibre les entrées exactes pour l'onglet **Analyse** (`xG Dom`, `xGA Dom`, `xG Ext`, `xGA Ext`, `Moy. Ligue`, `Cotes 1X2 / O2.5 / BTTS`) et liste les biais contextuels (turnover, blessures clés, enjeu).
- **`/quant-audit [cote, formule ou extrait de code]`** : Audite l'overround (Vig bookmaker), le risque de ruine, la sensibilité de $\lambda$ ou la logique mathématique.
- **`/worker-endpoint [besoin API]`** : Génère ou étend `worker/worker.js` pour interroger une API Football / Odds avec cache Edge Cloudflare (`caches.default`) et protection des secrets.
- **`/debug-pwa [symptôme]`** : Diagnostic structuré en 3 blocs : **Cause racine**, **Code complet corrigé**, **Test mobile & vidage Service Worker**.

---

# 📦 PARTIE 2 — CODE SOURCE COMPLET DU PROJET (SOURCE OF TRUTH)

### Arborescence du Dépôt GitHub
```text
quantpitch-pwa/
├── README.md
├── wrangler.toml
├── worker/
│   └── worker.js
└── public/
    ├── index.html
    ├── styles.css
    ├── app.js
    ├── manifest.json
    ├── sw.js
    └── icon.svg
```

---

<file path="README.md">
```markdown
# QuantPitch PWA — Application Quantitative Football (A à Z)

Application web progressive (PWA) mobile-first dédiée à l'analyse statistique des matchs de football (**Loi de Poisson + Correction Dixon-Coles + xG/xGA + Critère de Kelly Fractionnaire + Journal Bankroll**).

## 1. Déploiement Express sur GitHub + Cloudflare Pages (Gratuit)
1. Crée un dépôt privé sur **GitHub** (ex. `quantpitch-pwa`) et pousse les dossiers `public/`, `worker/` et `wrangler.toml`.
2. Connecte-toi sur **Cloudflare Dashboard → Workers & Pages → Create → Pages → Connect to Git**.
3. Sélectionne ton dépôt `quantpitch-pwa` :
   - **Framework preset** : `None`
   - **Build command** : *(laisser vide)*
   - **Build output directory** : `public`
4. Clique sur **Save and Deploy**. Ton application est en ligne sur `https://quantpitch-pwa.pages.dev`.
5. Ouvre ce lien sur Chrome (Android) ou Safari (iOS) → Menu → **Ajouter à l'écran d'accueil**.

## 2. Déploiement Optionnel du Cloudflare Worker (API Live)
```bash
npm install -g wrangler
wrangler login
wrangler secret put API_FOOTBALL_KEY
wrangler deploy
```
Colle ensuite l'URL du Worker dans l'onglet **Réglages** de l'application.
```
</file>

---

<file path="wrangler.toml">
```toml
name = "quantpitch-api"
main = "worker/worker.js"
compatibility_date = "2026-11-01"

[vars]
ALLOWED_ORIGIN = "*"

# Pour ajouter ta clé API en toute sécurité sans la mettre dans GitHub :
# npx wrangler secret put API_FOOTBALL_KEY
```
</file>

---

<file path="worker/worker.js">
```javascript
/**
 * QuantPitch Cloudflare Worker — Secure API Proxy & Edge Cache
 * Protects API keys (API-Football / The Odds API) and caches responses at the Edge.
 */

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);

    const corsHeaders = {
      'Access-Control-Allow-Origin': env.ALLOWED_ORIGIN || '*',
      'Access-Control-Allow-Methods': 'GET, OPTIONS',
      'Access-Control-Allow-Headers': 'Content-Type',
      'Content-Type': 'application/json; charset=utf-8'
    };

    if (request.method === 'OPTIONS') {
      return new Response(null, { headers: corsHeaders });
    }

    if (url.pathname === '/api/health') {
      return new Response(
        JSON.stringify({ status: 'ok', service: 'quantpitch-worker', timestamp: Date.now() }),
        { headers: corsHeaders }
      );
    }

    // Route Proxy : /api/team-stats?team=541&league=140&season=2026
    if (url.pathname === '/api/team-stats') {
      if (!env.API_FOOTBALL_KEY) {
        return new Response(
          JSON.stringify({ error: 'API_FOOTBALL_KEY non configurée dans Cloudflare Secrets.' }),
          { status: 500, headers: corsHeaders }
        );
      }

      const team = url.searchParams.get('team');
      const league = url.searchParams.get('league');
      const season = url.searchParams.get('season') || '2026';

      if (!team || !league) {
        return new Response(
          JSON.stringify({ error: 'Paramètres requis : team et league' }),
          { status: 400, headers: corsHeaders }
        );
      }

      // Cache Edge Cloudflare (TTL 6 heures)
      const cache = caches.default;
      const cacheKey = new Request(url.toString(), request);
      const cachedResponse = await cache.match(cacheKey);
      if (cachedResponse) return cachedResponse;

      const upstreamUrl = `https://v3.football.api-sports.io/teams/statistics?team=${encodeURIComponent(team)}&league=${encodeURIComponent(league)}&season=${encodeURIComponent(season)}`;
      const upstreamRes = await fetch(upstreamUrl, {
        headers: {
          'x-apisports-key': env.API_FOOTBALL_KEY
        }
      });

      const data = await upstreamRes.text();
      const response = new Response(data, {
        status: upstreamRes.status,
        headers: {
          ...corsHeaders,
          'Cache-Control': 'public, max-age=21600'
        }
      });

      ctx.waitUntil(cache.put(cacheKey, response.clone()));
      return response;
    }

    return new Response(
      JSON.stringify({ error: 'Route inconnue. Utilise /api/health ou /api/team-stats' }),
      { status: 404, headers: corsHeaders }
    );
  }
};
```
</file>

---

<file path="public/manifest.json">
```json
{
  "name": "QuantPitch — Football Quant & Kelly PWA",
  "short_name": "QuantPitch",
  "description": "Analyse quantitative football : Poisson, Dixon-Coles, xG/xGA, Value Bets et Critère de Kelly.",
  "start_url": "./index.html",
  "display": "standalone",
  "orientation": "portrait",
  "background_color": "#080c14",
  "theme_color": "#080c14",
  "icons": [
    {
      "src": "./icon.svg",
      "sizes": "any",
      "type": "image/svg+xml",
      "purpose": "any maskable"
    }
  ]
}
```
</file>

---

<file path="public/icon.svg">
```xml
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
  <rect width="512" height="512" rx="112" fill="#080c14"/>
  <circle cx="256" cy="256" r="176" fill="none" stroke="#1e293b" stroke-width="18"/>
  <path d="M132 318 L206 238 L268 274 L382 168" fill="none" stroke="#10b981" stroke-width="26" stroke-linecap="round" stroke-linejoin="round"/>
  <circle cx="382" cy="168" r="22" fill="#06b6d4"/>
</svg>
```
</file>

---

<file path="public/sw.js">
```javascript
const CACHE_NAME = 'quantpitch-pwa-v1.0.0';
const STATIC_ASSETS = [
  './',
  './index.html',
  './styles.css',
  './app.js',
  './manifest.json',
  './icon.svg'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(STATIC_ASSETS))
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys
          .filter((key) => key !== CACHE_NAME)
          .map((key) => caches.delete(key))
      )
    )
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);

  // Network-first pour les appels API
  if (url.pathname.startsWith('/api/')) {
    event.respondWith(
      fetch(event.request).catch(() =>
        new Response(JSON.stringify({ error: 'Mode hors-ligne actif' }), {
          headers: { 'Content-Type': 'application/json' },
          status: 503
        })
      )
    );
    return;
  }

  // Cache-first pour les fichiers statiques de la PWA
  event.respondWith(
    caches.match(event.request).then((cached) => {
      return (
        cached ||
        fetch(event.request).then((response) => {
          if (
            event.request.method === 'GET' &&
            response.status === 200 &&
            response.type === 'basic'
          ) {
            const clone = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(event.request, clone));
          }
          return response;
        })
      );
    })
  );
});
```
</file>

---

<file path="public/index.html">
```html
<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
  <meta name="theme-color" content="#080c14" />
  <meta name="apple-mobile-web-app-capable" content="yes" />
  <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent" />
  <title>QuantPitch — Football Quant & Kelly PWA</title>
  <link rel="manifest" href="./manifest.json" />
  <link rel="icon" type="image/svg+xml" href="./icon.svg" />
  <link rel="stylesheet" href="./styles.css" />
</head>
<body>
  <div class="app-shell">
    <!-- TOPBAR -->
    <header class="topbar">
      <div class="brand">
        <div class="brand-badge">xG</div>
        <div>
          <h1>QuantPitch</h1>
          <span>Poisson · Dixon-Coles · Kelly</span>
        </div>
      </div>
      <div class="bankroll-pill" id="header-bankroll">1000.00 MAD</div>
    </header>

    <main class="content">
      <!-- TAB 1: ANALYSEUR POISSON & xG -->
      <section id="tab-analyze" class="tab-panel active">
        <div class="preset-row">
          <button class="chip" data-preset="clasico">⚡ Real Madrid vs Barça</button>
          <button class="chip" data-preset="pl">🏴 Arsenal vs Liverpool</button>
          <button class="chip" data-preset="botola">🇲🇦 Raja CA vs Wydad AC</button>
        </div>

        <div class="card">
          <div class="card-header">
            <span class="card-title">1. Données xG / xGA du Match</span>
            <span class="badge badge-neutral" id="vig-badge">Vig 1X2: --</span>
          </div>

          <div class="grid-2">
            <div class="field">
              <label>Équipe Domicile (1)</label>
              <input type="text" id="home-name" value="Real Madrid" />
            </div>
            <div class="field">
              <label>Équipe Extérieur (2)</label>
              <input type="text" id="away-name" value="FC Barcelone" />
            </div>
          </div>

          <div class="grid-2">
            <div class="field">
              <label>xG Domicile (Attaque 1)</label>
              <input type="number" step="0.01" id="home-xg" value="2.15" />
            </div>
            <div class="field">
              <label>xGA Domicile (Défense 1)</label>
              <input type="number" step="0.01" id="home-xga" value="0.92" />
            </div>
          </div>

          <div class="grid-2">
            <div class="field">
              <label>xG Extérieur (Attaque 2)</label>
              <input type="number" step="0.01" id="away-xg" value="1.88" />
            </div>
            <div class="field">
              <label>xGA Extérieur (Défense 2)</label>
              <input type="number" step="0.01" id="away-xga" value="1.10" />
            </div>
          </div>

          <div class="grid-2">
            <div class="field">
              <label>Moy. Buts Ligue (Dom)</label>
              <input type="number" step="0.01" id="league-home-avg" value="1.52" />
            </div>
            <div class="field">
              <label>Moy. Buts Ligue (Ext)</label>
              <input type="number" step="0.01" id="league-away-avg" value="1.21" />
            </div>
          </div>

          <button class="btn btn-primary" id="btn-run-model">Calculer les Probabilités</button>
        </div>

        <!-- RÉSULTATS DU MODÈLE -->
        <div class="card" id="model-results-card">
          <div class="card-header">
            <span class="card-title">2. Espérance de Buts (λ) & 1X2</span>
            <span class="badge badge-ev" id="dc-indicator">Dixon-Coles ρ = -0.08</span>
          </div>

          <div class="lambda-box">
            <div>
              <div class="lambda-val" id="res-lambda-h">1.56</div>
              <div class="lambda-lbl" id="lbl-lambda-h">λ Domicile</div>
            </div>
            <div class="mono" style="color:var(--muted);font-weight:700;">VS</div>
            <div>
              <div class="lambda-val" id="res-lambda-a">1.14</div>
              <div class="lambda-lbl" id="lbl-lambda-a">λ Extérieur</div>
            </div>
          </div>

          <div class="prob-bar-wrap">
            <div class="prob-labels">
              <span style="color:#10b981;" id="txt-p1">1: 47.2%</span>
              <span style="color:#94a3b8;" id="txt-px">X: 25.1%</span>
              <span style="color:#06b6d4;" id="txt-p2">2: 27.7%</span>
            </div>
            <div class="prob-bar">
              <div class="seg-1" id="bar-p1" style="width:47.2%"></div>
              <div class="seg-x" id="bar-px" style="width:25.1%"></div>
              <div class="seg-2" id="bar-p2" style="width:27.7%"></div>
            </div>
          </div>

          <div id="derived-markets-list"></div>
        </div>

        <!-- TOP SCORES & MATRICE -->
        <div class="card">
          <div class="card-header">
            <span class="card-title">3. Top Scores Exacts & Matrice</span>
          </div>
          <div id="top-scores-list" style="margin-bottom:12px;"></div>
          <div class="matrix-grid" id="score-matrix"></div>
        </div>
      </section>

      <!-- TAB 2: VALUE BETS & KELLY -->
      <section id="tab-value" class="tab-panel">
        <div class="card">
          <div class="card-header">
            <span class="card-title">Cotes Bookmaker (MDJS / 1xBet)</span>
            <span class="badge badge-neutral" id="kelly-mode-badge">Kelly 0.25x</span>
          </div>

          <div class="grid-3">
            <div class="field">
              <label>Cote 1</label>
              <input type="number" step="0.01" id="odd-1" value="2.25" />
            </div>
            <div class="field">
              <label>Cote X</label>
              <input type="number" step="0.01" id="odd-x" value="3.55" />
            </div>
            <div class="field">
              <label>Cote 2</label>
              <input type="number" step="0.01" id="odd-2" value="3.20" />
            </div>
          </div>

          <div class="grid-2">
            <div class="field">
              <label>Over 2.5 Buts</label>
              <input type="number" step="0.01" id="odd-o25" value="1.78" />
            </div>
            <div class="field">
              <label>Under 2.5 Buts</label>
              <input type="number" step="0.01" id="odd-u25" value="2.05" />
            </div>
          </div>

          <div class="grid-2">
            <div class="field">
              <label>BTTS Oui (GG)</label>
              <input type="number" step="0.01" id="odd-btts-y" value="1.68" />
            </div>
            <div class="field">
              <label>BTTS Non (NG)</label>
              <input type="number" step="0.01" id="odd-btts-n" value="2.15" />
            </div>
          </div>

          <button class="btn btn-primary" id="btn-scan-value">Scanner la Value & Calculer Kelly</button>
        </div>

        <div id="value-results-container"></div>
      </section>

      <!-- TAB 3: JOURNAL & BANKROLL -->
      <section id="tab-journal" class="tab-panel">
        <div class="kpi-grid">
          <div class="kpi-box">
            <span>Bankroll Actuelle</span>
            <strong id="kpi-bankroll" style="color:var(--accent);">1000.00 MAD</strong>
          </div>
          <div class="kpi-box">
            <span>Profit / Perte Net</span>
            <strong id="kpi-pnl">0.00 MAD</strong>
          </div>
          <div class="kpi-box">
            <span>Yield (ROI / Mises)</span>
            <strong id="kpi-yield">0.0%</strong>
          </div>
          <div class="kpi-box">
            <span>Taux de Réussite</span>
            <strong id="kpi-winrate">0.0%</strong>
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <span class="card-title">Historique des Paris</span>
            <button class="btn btn-secondary btn-sm" id="btn-export-json">Exporter JSON</button>
          </div>
          <div id="bets-list"></div>
        </div>
      </section>

      <!-- TAB 4: CONFIGURATION & API WORKER -->
      <section id="tab-settings" class="tab-panel">
        <div class="card">
          <div class="card-header">
            <span class="card-title">Gestion du Risque & Modèle</span>
          </div>

          <div class="grid-2">
            <div class="field">
              <label>Capital Initial</label>
              <input type="number" step="10" id="set-bankroll" value="1000" />
            </div>
            <div class="field">
              <label>Devise</label>
              <select id="set-currency">
                <option value="MAD" selected>MAD (DH)</option>
                <option value="€">EUR (€)</option>
                <option value="$">USD ($)</option>
              </select>
            </div>
          </div>

          <div class="grid-2">
            <div class="field">
              <label>Fraction de Kelly</label>
              <select id="set-kelly">
                <option value="0.25" selected>Quarter Kelly (0.25x - Prudent)</option>
                <option value="0.5">Half Kelly (0.50x - Équilibré)</option>
                <option value="1">Full Kelly (1.00x - Agressif)</option>
              </select>
            </div>
            <div class="field">
              <label>Plafond Mise Max (%)</label>
              <input type="number" step="0.5" min="0.5" max="20" id="set-max-stake" value="5" />
            </div>
          </div>

          <div class="field">
            <label>Paramètre Dixon-Coles ρ (Corrélation scores faibles)</label>
            <input type="number" step="0.01" min="-0.20" max="0" id="set-rho" value="-0.08" />
            <p class="helper-text">Défaut : -0.08. Corrige la sous-estimation des 0-0 et 1-1 par la loi de Poisson standard.</p>
          </div>

          <div class="field">
            <label>URL Cloudflare Worker (Optionnel - Mode Live API)</label>
            <input type="text" id="set-worker-url" placeholder="https://quantpitch-api.ton-compte.workers.dev" />
          </div>

          <button class="btn btn-primary" id="btn-save-settings">Enregistrer les Paramètres</button>
        </div>

        <div class="card">
          <div class="card-header">
            <span class="card-title">Sauvegarde & Réinitialisation</span>
          </div>
          <div class="grid-2">
            <label class="btn btn-secondary" style="cursor:pointer;">
              Importer JSON
              <input type="file" id="input-import-json" accept=".json" style="display:none;" />
            </label>
            <button class="btn btn-secondary" id="btn-reset-bets" style="color:var(--danger);">Vider Journal</button>
          </div>
        </div>
      </section>
    </main>

    <!-- BOTTOM NAVIGATION -->
    <nav class="bottom-nav">
      <button class="nav-btn active" data-target="tab-analyze">
        <span class="nav-icon">📊</span>
        <span>Analyse</span>
      </button>
      <button class="nav-btn" data-target="tab-value">
        <span class="nav-icon">🎯</span>
        <span>Value & Kelly</span>
      </button>
      <button class="nav-btn" data-target="tab-journal">
        <span class="nav-icon">💼</span>
        <span>Bankroll</span>
      </button>
      <button class="nav-btn" data-target="tab-settings">
        <span class="nav-icon">⚙️</span>
        <span>Réglages</span>
      </button>
    </nav>
  </div>

  <script src="./app.js"></script>
</body>
</html>
```
</file>

---

<file path="public/styles.css">
```css
:root {
  --bg: #080c14;
  --surface: #101726;
  --surface-2: #172033;
  --border: #23304a;
  --text: #f1f5f9;
  --muted: #94a3b8;
  --accent: #10b981;
  --accent-dim: rgba(16, 185, 129, 0.14);
  --cyan: #06b6d4;
  --warn: #f59e0b;
  --danger: #ef4444;
  --danger-dim: rgba(239, 68, 68, 0.14);
  --radius: 14px;
  --font: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
  --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
}

* {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
  -webkit-tap-highlight-color: transparent;
}

html, body {
  background: var(--bg);
  color: var(--text);
  font-family: var(--font);
  font-size: 15px;
  line-height: 1.45;
  min-height: 100dvh;
  overflow-x: hidden;
}

.app-shell {
  max-width: 540px;
  margin: 0 auto;
  padding-bottom: 86px;
}

/* Header */
.topbar {
  position: sticky;
  top: 0;
  z-index: 30;
  background: rgba(8, 12, 20, 0.9);
  backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--border);
  padding: 12px 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
}

.brand-badge {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  background: linear-gradient(135deg, var(--accent), var(--cyan));
  color: #041014;
  font-weight: 800;
  font-size: 13px;
  display: grid;
  place-items: center;
  font-family: var(--mono);
}

.brand h1 {
  font-size: 16px;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.brand span {
  display: block;
  font-size: 11px;
  color: var(--muted);
}

.bankroll-pill {
  background: var(--surface-2);
  border: 1px solid var(--border);
  padding: 6px 11px;
  border-radius: 999px;
  font-family: var(--mono);
  font-size: 12px;
  font-weight: 700;
  color: var(--accent);
}

/* Main Content */
.content {
  padding: 14px 14px 24px;
}

.tab-panel {
  display: none;
  animation: fadeIn 0.18s ease;
}

.tab-panel.active {
  display: block;
}

@keyframes fadeIn {
  from { opacity: 0; transform: translateY(4px); }
  to { opacity: 1; transform: translateY(0); }
}

/* Cards */
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 14px;
  margin-bottom: 12px;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.card-title {
  font-size: 13px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--cyan);
}

/* Preset Pills */
.preset-row {
  display: flex;
  gap: 8px;
  overflow-x: auto;
  padding-bottom: 4px;
  margin-bottom: 12px;
  scrollbar-width: none;
}
.preset-row::-webkit-scrollbar { display: none; }

.chip {
  background: var(--surface-2);
  border: 1px solid var(--border);
  color: var(--text);
  padding: 7px 12px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
}
.chip:active {
  border-color: var(--accent);
  color: var(--accent);
}

/* Forms */
.grid-2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}

.grid-3 {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
}

.field {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin-bottom: 10px;
}

.field label {
  font-size: 11px;
  font-weight: 600;
  color: var(--muted);
}

input, select {
  width: 100%;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 10px;
  color: var(--text);
  padding: 10px 11px;
  font-size: 14px;
  font-family: var(--mono);
  min-height: 42px;
}

input[type="text"] {
  font-family: var(--font);
  font-weight: 600;
}

input:focus, select:focus {
  outline: none;
  border-color: var(--accent);
}

.btn {
  width: 100%;
  min-height: 46px;
  border: none;
  border-radius: 11px;
  font-weight: 700;
  font-size: 14px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  transition: transform 0.1s ease, opacity 0.15s ease;
}
.btn:active { transform: scale(0.985); }

.btn-primary {
  background: linear-gradient(135deg, var(--accent), #059669);
  color: #03150e;
}

.btn-secondary {
  background: var(--surface-2);
  border: 1px solid var(--border);
  color: var(--text);
}

.btn-sm {
  min-height: 34px;
  padding: 0 10px;
  font-size: 12px;
  width: auto;
}

/* Lambda Summary Banner */
.lambda-box {
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  align-items: center;
  text-align: center;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 12px;
  margin-bottom: 12px;
}

.lambda-val {
  font-family: var(--mono);
  font-size: 22px;
  font-weight: 800;
  color: var(--accent);
}

.lambda-lbl {
  font-size: 11px;
  color: var(--muted);
}

/* Probability Bars */
.prob-bar-wrap {
  margin-bottom: 12px;
}

.prob-labels {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  font-weight: 700;
  font-family: var(--mono);
  margin-bottom: 6px;
}

.prob-bar {
  height: 12px;
  border-radius: 999px;
  overflow: hidden;
  display: flex;
  background: var(--bg);
}

.seg-1 { background: #10b981; }
.seg-x { background: #64748b; }
.seg-2 { background: #06b6d4; }

/* Market Rows */
.market-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 9px 0;
  border-bottom: 1px solid rgba(35, 48, 74, 0.6);
  font-size: 13px;
}
.market-row:last-child { border-bottom: none; }

.mono { font-family: var(--mono); }

.badge {
  padding: 3px 8px;
  border-radius: 6px;
  font-family: var(--mono);
  font-size: 11px;
  font-weight: 700;
}
.badge-ev { background: var(--accent-dim); color: var(--accent); border: 1px solid rgba(16,185,129,0.35); }
.badge-no { background: var(--danger-dim); color: var(--danger); }
.badge-neutral { background: var(--surface-2); color: var(--muted); }

/* Exact Score Matrix */
.matrix-grid {
  display: grid;
  grid-template-columns: repeat(6, 1fr);
  gap: 4px;
  font-family: var(--mono);
  font-size: 10px;
}

.matrix-cell {
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 6px 2px;
  text-align: center;
}

.matrix-header {
  background: var(--surface-2);
  color: var(--cyan);
  font-weight: 700;
}

/* Value Bet Cards */
.value-item {
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 12px;
  margin-bottom: 10px;
}
.value-item.positive {
  border-color: rgba(16, 185, 129, 0.55);
  background: linear-gradient(180deg, rgba(16, 185, 129, 0.07), var(--bg));
}

.value-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.value-metrics {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 6px;
  text-align: center;
  background: var(--surface);
  padding: 8px 4px;
  border-radius: 8px;
  margin-bottom: 8px;
}

.vm-lbl { font-size: 10px; color: var(--muted); }
.vm-val { font-family: var(--mono); font-size: 12px; font-weight: 700; }

/* KPI Grid */
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 8px;
  margin-bottom: 12px;
}

.kpi-box {
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 10px 12px;
}

.kpi-box span { font-size: 11px; color: var(--muted); }
.kpi-box strong { display: block; font-family: var(--mono); font-size: 17px; margin-top: 2px; }

/* Bottom Nav */
.bottom-nav {
  position: fixed;
  bottom: 0;
  left: 50%;
  transform: translateX(-50%);
  width: 100%;
  max-width: 540px;
  background: rgba(10, 15, 26, 0.96);
  backdrop-filter: blur(14px);
  border-top: 1px solid var(--border);
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  padding: 6px 4px calc(6px + env(safe-area-inset-bottom));
  z-index: 40;
}

.nav-btn {
  background: none;
  border: none;
  color: var(--muted);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 3px;
  min-height: 48px;
  font-size: 11px;
  font-weight: 600;
  cursor: pointer;
}

.nav-btn.active {
  color: var(--accent);
}

.nav-icon {
  font-size: 18px;
  line-height: 1;
}

.helper-text {
  font-size: 12px;
  color: var(--muted);
  margin-top: 6px;
}
```
</file>

---

<file path="public/app.js">
```javascript
/* QuantPitch PWA — Quantitative Football Engine (Poisson + Dixon-Coles + Fractional Kelly) */

const STORAGE_SETTINGS = 'quantpitch_settings_v1';
const STORAGE_BETS = 'quantpitch_bets_v1';

const DEFAULT_SETTINGS = {
  bankroll: 1000,
  currency: 'MAD',
  kellyFraction: 0.25,
  maxStakePct: 5,
  rho: -0.08,
  workerUrl: ''
};

const PRESETS = {
  clasico: {
    homeName: 'Real Madrid',
    awayName: 'FC Barcelone',
    homeXg: 2.15,
    homeXga: 0.92,
    awayXg: 1.88,
    awayXga: 1.10,
    leagueHome: 1.52,
    leagueAway: 1.21,
    odds: { o1: 2.25, ox: 3.55, o2: 3.20, o25: 1.78, u25: 2.05, bttsY: 1.68, bttsN: 2.15 }
  },
  pl: {
    homeName: 'Arsenal',
    awayName: 'Liverpool',
    homeXg: 2.04,
    homeXga: 0.85,
    awayXg: 1.96,
    awayXga: 0.98,
    leagueHome: 1.60,
    leagueAway: 1.32,
    odds: { o1: 2.40, ox: 3.40, o2: 2.95, o25: 1.82, u25: 2.00, bttsY: 1.70, bttsN: 2.10 }
  },
  botola: {
    homeName: 'Raja CA',
    awayName: 'Wydad AC',
    homeXg: 1.48,
    homeXga: 0.78,
    awayXg: 1.25,
    awayXga: 0.88,
    leagueHome: 1.30,
    leagueAway: 0.98,
    odds: { o1: 2.35, ox: 2.95, o2: 3.30, o25: 2.45, u25: 1.52, bttsY: 2.20, bttsN: 1.62 }
  }
};

let settings = loadSettings();
let bets = loadBets();
let lastModel = null;

function loadSettings() {
  try {
    const raw = localStorage.getItem(STORAGE_SETTINGS);
    return raw ? { ...DEFAULT_SETTINGS, ...JSON.parse(raw) } : { ...DEFAULT_SETTINGS };
  } catch {
    return { ...DEFAULT_SETTINGS };
  }
}

function saveSettings() {
  localStorage.setItem(STORAGE_SETTINGS, JSON.stringify(settings));
}

function loadBets() {
  try {
    const raw = localStorage.getItem(STORAGE_BETS);
    return raw ? JSON.parse(raw) : [];
  } catch {
    return [];
  }
}

function saveBets() {
  localStorage.setItem(STORAGE_BETS, JSON.stringify(bets));
}

/* --- MATH ENGINE --- */
function factorial(n) {
  if (n <= 1) return 1;
  let r = 1;
  for (let i = 2; i <= n; i++) r *= i;
  return r;
}

function poissonPmf(k, lambda) {
  if (lambda <= 0) return k === 0 ? 1 : 0;
  return (Math.pow(lambda, k) * Math.exp(-lambda)) / factorial(k);
}

function dixonColesTau(x, y, lambdaH, lambdaA, rho) {
  if (x === 0 && y === 0) return 1 - lambdaH * lambdaA * rho;
  if (x === 1 && y === 0) return 1 + lambdaA * rho;
  if (x === 0 && y === 1) return 1 + lambdaH * rho;
  if (x === 1 && y === 1) return 1 - rho;
  return 1;
}

function computeMatchModel(params) {
  const { homeXg, homeXga, awayXg, awayXga, leagueHome, leagueAway, rho } = params;

  const attH = homeXg / Math.max(leagueHome, 0.2);
  const defH = homeXga / Math.max(leagueAway, 0.2);
  const attA = awayXg / Math.max(leagueAway, 0.2);
  const defA = awayXga / Math.max(leagueHome, 0.2);

  const lambdaH = Math.max(0.05, attH * defA * leagueHome);
  const lambdaA = Math.max(0.05, attA * defH * leagueAway);

  const maxGoals = 8;
  const matrix = [];
  let sumProb = 0;

  for (let h = 0; h <= maxGoals; h++) {
    const row = [];
    const pH = poissonPmf(h, lambdaH);
    for (let a = 0; a <= maxGoals; a++) {
      const pA = poissonPmf(a, lambdaA);
      const tau = Math.max(0.01, dixonColesTau(h, a, lambdaH, lambdaA, rho));
      const p = pH * pA * tau;
      row.push(p);
      sumProb += p;
    }
    matrix.push(row);
  }

  let p1 = 0, px = 0, p2 = 0;
  let o15 = 0, o25 = 0, o35 = 0;
  let bttsYes = 0;
  const exactScores = [];

  for (let h = 0; h <= maxGoals; h++) {
    for (let a = 0; a <= maxGoals; a++) {
      matrix[h][a] /= sumProb;
      const p = matrix[h][a];

      if (h > a) p1 += p;
      else if (h === a) px += p;
      else p2 += p;

      const total = h + a;
      if (total > 1.5) o15 += p;
      if (total > 2.5) o25 += p;
      if (total > 3.5) o35 += p;

      if (h > 0 && a > 0) bttsYes += p;

      exactScores.push({ score: `${h}-${a}`, prob: p });
    }
  }

  exactScores.sort((a, b) => b.prob - a.prob);

  return {
    lambdaH,
    lambdaA,
    p1,
    px,
    p2,
    dc1X: p1 + px,
    dc12: p1 + p2,
    dcX2: px + p2,
    o15,
    u15: 1 - o15,
    o25,
    u25: 1 - o25,
    o35,
    u35: 1 - o35,
    bttsYes,
    bttsNo: 1 - bttsYes,
    matrix,
    topScores: exactScores.slice(0, 6)
  };
}

/* --- UI RENDERING --- */
function fmtPct(p) {
  return (p * 100).toFixed(1) + '%';
}

function fmtOdd(p) {
  return p > 0.001 ? (1 / p).toFixed(2) : '999';
}

function getCurrentBankroll() {
  const netPnl = bets.reduce((acc, b) => acc + (Number(b.pnl) || 0), 0);
  return Math.max(0, Number(settings.bankroll) + netPnl);
}

function updateHeaderBankroll() {
  const current = getCurrentBankroll();
  document.getElementById('header-bankroll').textContent = `${current.toFixed(2)} ${settings.currency}`;
}

function runAnalysis() {
  const homeName = document.getElementById('home-name').value.trim() || 'Domicile';
  const awayName = document.getElementById('away-name').value.trim() || 'Extérieur';

  const params = {
    homeXg: parseFloat(document.getElementById('home-xg').value) || 1.4,
    homeXga: parseFloat(document.getElementById('home-xga').value) || 1.1,
    awayXg: parseFloat(document.getElementById('away-xg').value) || 1.2,
    awayXga: parseFloat(document.getElementById('away-xga').value) || 1.3,
    leagueHome: parseFloat(document.getElementById('league-home-avg').value) || 1.52,
    leagueAway: parseFloat(document.getElementById('league-away-avg').value) || 1.21,
    rho: Number(settings.rho)
  };

  lastModel = { homeName, awayName, ...computeMatchModel(params) };

  document.getElementById('res-lambda-h').textContent = lastModel.lambdaH.toFixed(2);
  document.getElementById('res-lambda-a').textContent = lastModel.lambdaA.toFixed(2);
  document.getElementById('lbl-lambda-h').textContent = `λ ${homeName}`;
  document.getElementById('lbl-lambda-a').textContent = `λ ${awayName}`;
  document.getElementById('dc-indicator').textContent = `Dixon-Coles ρ = ${settings.rho}`;

  const p1s = (lastModel.p1 * 100).toFixed(1);
  const pxs = (lastModel.px * 100).toFixed(1);
  const p2s = (lastModel.p2 * 100).toFixed(1);

  document.getElementById('txt-p1').textContent = `1: ${p1s}% (${fmtOdd(lastModel.p1)})`;
  document.getElementById('txt-px').textContent = `X: ${pxs}% (${fmtOdd(lastModel.px)})`;
  document.getElementById('txt-p2').textContent = `2: ${p2s}% (${fmtOdd(lastModel.p2)})`;

  document.getElementById('bar-p1').style.width = `${p1s}%`;
  document.getElementById('bar-px').style.width = `${pxs}%`;
  document.getElementById('bar-p2').style.width = `${p2s}%`;

  const rows = [
    { name: `Double Chance 1X (${homeName} ou Nul)`, prob: lastModel.dc1X },
    { name: `Double Chance X2 (Nul ou ${awayName})`, prob: lastModel.dcX2 },
    { name: 'Plus de 1.5 Buts (Over 1.5)', prob: lastModel.o15 },
    { name: 'Plus de 2.5 Buts (Over 2.5)', prob: lastModel.o25 },
    { name: 'Moins de 2.5 Buts (Under 2.5)', prob: lastModel.u25 },
    { name: 'Les 2 Équipes Marquent — OUI (GG)', prob: lastModel.bttsYes },
    { name: 'Les 2 Équipes Marquent — NON (NG)', prob: lastModel.bttsNo }
  ];

  document.getElementById('derived-markets-list').innerHTML = rows
    .map(
      (r) => `
      <div class="market-row">
        <span>${r.name}</span>
        <span class="mono"><strong>${fmtPct(r.prob)}</strong> <span style="color:var(--muted)">@${fmtOdd(r.prob)}</span></span>
      </div>`
    )
    .join('');

  document.getElementById('top-scores-list').innerHTML = lastModel.topScores
    .map(
      (s) => `
      <div class="market-row">
        <span>Score Exact <strong>${s.score}</strong></span>
        <span class="badge badge-neutral">${fmtPct(s.prob)} · Cote juste ${fmtOdd(s.prob)}</span>
      </div>`
    )
    .join('');

  let gridHtml = `<div class="matrix-cell matrix-header">D / E</div>`;
  for (let a = 0; a <= 4; a++) {
    gridHtml += `<div class="matrix-cell matrix-header">${a}</div>`;
  }
  for (let h = 0; h <= 4; h++) {
    gridHtml += `<div class="matrix-cell matrix-header">${h}</div>`;
    for (let a = 0; a <= 4; a++) {
      const p = lastModel.matrix[h][a];
      const alpha = Math.min(0.45, p * 3.2).toFixed(2);
      gridHtml += `<div class="matrix-cell" style="background:rgba(16,185,129,${alpha})">${(p * 100).toFixed(1)}%</div>`;
    }
  }
  document.getElementById('score-matrix').innerHTML = gridHtml;

  scanValueBets();
}

function scanValueBets() {
  if (!lastModel) runAnalysis();

  const o1 = parseFloat(document.getElementById('odd-1').value) || 0;
  const ox = parseFloat(document.getElementById('odd-x').value) || 0;
  const o2 = parseFloat(document.getElementById('odd-2').value) || 0;
  const o25 = parseFloat(document.getElementById('odd-o25').value) || 0;
  const u25 = parseFloat(document.getElementById('odd-u25').value) || 0;
  const bttsY = parseFloat(document.getElementById('odd-btts-y').value) || 0;
  const bttsN = parseFloat(document.getElementById('odd-btts-n').value) || 0;

  if (o1 > 1 && ox > 1 && o2 > 1) {
    const vig = (1 / o1 + 1 / ox + 1 / o2 - 1) * 100;
    document.getElementById('vig-badge').textContent = `Vig 1X2: ${vig.toFixed(1)}%`;
  }

  document.getElementById('kelly-mode-badge').textContent = `Kelly ${settings.kellyFraction}x · Cap ${settings.maxStakePct}%`;

  const candidates = [
    { key: '1', label: `Victoire ${lastModel.homeName} (1)`, prob: lastModel.p1, odd: o1 },
    { key: 'X', label: 'Match Nul (X)', prob: lastModel.px, odd: ox },
    { key: '2', label: `Victoire ${lastModel.awayName} (2)`, prob: lastModel.p2, odd: o2 },
    { key: 'O2.5', label: 'Over 2.5 Buts', prob: lastModel.o25, odd: o25 },
    { key: 'U2.5', label: 'Under 2.5 Buts', prob: lastModel.u25, odd: u25 },
    { key: 'GG', label: 'BTTS Oui (GG)', prob: lastModel.bttsYes, odd: bttsY },
    { key: 'NG', label: 'BTTS Non (NG)', prob: lastModel.bttsNo, odd: bttsN }
  ];

  const bankroll = getCurrentBankroll();
  const container = document.getElementById('value-results-container');

  container.innerHTML = candidates
    .filter((c) => c.odd > 1.01)
    .map((c) => {
      const ev = c.prob * c.odd - 1;
      const evPct = ev * 100;
      const fullKelly = ev > 0 ? ev / (c.odd - 1) : 0;
      const rawFracKelly = fullKelly * Number(settings.kellyFraction);
      const cappedPct = Math.min(rawFracKelly * 100, Number(settings.maxStakePct));
      const stake = ev > 0 ? (bankroll * cappedPct) / 100 : 0;
      const isValue = ev > 0.015;

      return `
        <div class="value-item ${isValue ? 'positive' : ''}">
          <div class="value-top">
            <strong>${c.label}</strong>
            <span class="badge ${isValue ? 'badge-ev' : 'badge-no'}">
              ${evPct >= 0 ? '+' : ''}${evPct.toFixed(1)}% EV
            </span>
          </div>
          <div class="value-metrics">
            <div>
              <div class="vm-lbl">Prob Modèle</div>
              <div class="vm-val">${fmtPct(c.prob)}</div>
            </div>
            <div>
              <div class="vm-lbl">Cote Book</div>
              <div class="vm-val">@${c.odd.toFixed(2)}</div>
            </div>
            <div>
              <div class="vm-lbl">Cote Juste</div>
              <div class="vm-val">@${fmtOdd(c.prob)}</div>
            </div>
            <div>
              <div class="vm-lbl">Mise Kelly</div>
              <div class="vm-val" style="color:${isValue ? 'var(--accent)' : 'var(--muted)'}">
                ${stake.toFixed(2)} ${settings.currency}
              </div>
            </div>
          </div>
          ${
            isValue
              ? `<button class="btn btn-primary btn-sm" style="width:100%;" onclick="logBet('${c.label.replace(/'/g, "\\'")}', ${c.odd}, ${c.prob.toFixed(4)}, ${evPct.toFixed(2)}, ${stake.toFixed(2)})">
                  + Enregistrer ce pari (${stake.toFixed(2)} ${settings.currency})
                </button>`
              : `<div class="helper-text" style="text-align:center;">Pas d'avantage statistique suffisant (No Bet)</div>`
          }
        </div>
      `;
    })
    .join('');
}

/* --- JOURNAL & BANKROLL --- */
window.logBet = function (market, odd, modelProb, edge, stake) {
  const match = `${lastModel.homeName} vs ${lastModel.awayName}`;
  bets.unshift({
    id: Date.now(),
    date: new Date().toLocaleDateString('fr-FR'),
    match,
    market,
    odd: Number(odd),
    modelProb: Number(modelProb),
    edge: Number(edge),
    stake: Number(stake),
    status: 'pending',
    pnl: 0
  });
  saveBets();
  renderJournal();
  updateHeaderBankroll();
  switchTab('tab-journal');
};

window.settleBet = function (id, status) {
  const bet = bets.find((b) => b.id === id);
  if (!bet) return;
  bet.status = status;
  if (status === 'won') bet.pnl = Number((bet.stake * (bet.odd - 1)).toFixed(2));
  else if (status === 'lost') bet.pnl = Number((-bet.stake).toFixed(2));
  else bet.pnl = 0;

  saveBets();
  renderJournal();
  updateHeaderBankroll();
};

window.deleteBet = function (id) {
  bets = bets.filter((b) => b.id !== id);
  saveBets();
  renderJournal();
  updateHeaderBankroll();
};

function renderJournal() {
  const currentBankroll = getCurrentBankroll();
  const netPnl = bets.reduce((acc, b) => acc + (Number(b.pnl) || 0), 0);
  const settled = bets.filter((b) => b.status === 'won' || b.status === 'lost');
  const totalStaked = settled.reduce((acc, b) => acc + Number(b.stake), 0);
  const wins = settled.filter((b) => b.status === 'won').length;

  const yieldPct = totalStaked > 0 ? (netPnl / totalStaked) * 100 : 0;
  const winRate = settled.length > 0 ? (wins / settled.length) * 100 : 0;

  document.getElementById('kpi-bankroll').textContent = `${currentBankroll.toFixed(2)} ${settings.currency}`;
  const pnlEl = document.getElementById('kpi-pnl');
  pnlEl.textContent = `${netPnl >= 0 ? '+' : ''}${netPnl.toFixed(2)} ${settings.currency}`;
  pnlEl.style.color = netPnl >= 0 ? 'var(--accent)' : 'var(--danger)';

  document.getElementById('kpi-yield').textContent = `${yieldPct >= 0 ? '+' : ''}${yieldPct.toFixed(1)}%`;
  document.getElementById('kpi-winrate').textContent = `${winRate.toFixed(1)}% (${wins}/${settled.length})`;

  const listEl = document.getElementById('bets-list');
  if (!bets.length) {
    listEl.innerHTML = `<p class="helper-text">Aucun pari enregistré. Scanne un match dans l'onglet Value & Kelly pour ajouter ta première position.</p>`;
    return;
  }

  listEl.innerHTML = bets
    .map(
      (b) => `
      <div class="value-item">
        <div class="value-top">
          <div>
            <strong>${b.match}</strong>
            <div class="helper-text" style="margin-top:2px;">${b.market} · @${b.odd.toFixed(2)} · Mise ${b.stake.toFixed(2)} ${settings.currency}</div>
          </div>
          <span class="badge ${b.status === 'won' ? 'badge-ev' : b.status === 'lost' ? 'badge-no' : 'badge-neutral'}">
            ${b.status === 'pending' ? 'En cours' : b.status === 'won' ? `+${b.pnl.toFixed(2)}` : `${b.pnl.toFixed(2)}`}
          </span>
        </div>
        <div style="display:flex;gap:6px;margin-top:8px;">
          <button class="btn btn-secondary btn-sm" onclick="settleBet(${b.id}, 'won')" style="color:var(--accent);">✓ Gagné</button>
          <button class="btn btn-secondary btn-sm" onclick="settleBet(${b.id}, 'lost')" style="color:var(--danger);">✕ Perdu</button>
          <button class="btn btn-secondary btn-sm" onclick="settleBet(${b.id}, 'void')">↺ Void</button>
          <button class="btn btn-secondary btn-sm" onclick="deleteBet(${b.id})" style="margin-left:auto;">🗑</button>
        </div>
      </div>`
    )
    .join('');
}

/* --- NAVIGATION & EVENTS --- */
function switchTab(targetId) {
  document.querySelectorAll('.tab-panel').forEach((p) => p.classList.remove('active'));
  document.querySelectorAll('.nav-btn').forEach((b) => b.classList.remove('active'));
  document.getElementById(targetId).classList.add('active');
  document.querySelector(`.nav-btn[data-target="${targetId}"]`).classList.add('active');
}

document.querySelectorAll('.nav-btn').forEach((btn) => {
  btn.addEventListener('click', () => switchTab(btn.dataset.target));
});

document.querySelectorAll('.chip[data-preset]').forEach((chip) => {
  chip.addEventListener('click', () => {
    const p = PRESETS[chip.dataset.preset];
    if (!p) return;
    document.getElementById('home-name').value = p.homeName;
    document.getElementById('away-name').value = p.awayName;
    document.getElementById('home-xg').value = p.homeXg;
    document.getElementById('home-xga').value = p.homeXga;
    document.getElementById('away-xg').value = p.awayXg;
    document.getElementById('away-xga').value = p.awayXga;
    document.getElementById('league-home-avg').value = p.leagueHome;
    document.getElementById('league-away-avg').value = p.leagueAway;

    document.getElementById('odd-1').value = p.odds.o1;
    document.getElementById('odd-x').value = p.odds.ox;
    document.getElementById('odd-2').value = p.odds.o2;
    document.getElementById('odd-o25').value = p.odds.o25;
    document.getElementById('odd-u25').value = p.odds.u25;
    document.getElementById('odd-btts-y').value = p.odds.bttsY;
    document.getElementById('odd-btts-n').value = p.odds.bttsN;

    runAnalysis();
  });
});

document.getElementById('btn-run-model').addEventListener('click', runAnalysis);
document.getElementById('btn-scan-value').addEventListener('click', scanValueBets);

document.getElementById('btn-save-settings').addEventListener('click', () => {
  settings.bankroll = parseFloat(document.getElementById('set-bankroll').value) || 1000;
  settings.currency = document.getElementById('set-currency').value || 'MAD';
  settings.kellyFraction = parseFloat(document.getElementById('set-kelly').value) || 0.25;
  settings.maxStakePct = parseFloat(document.getElementById('set-max-stake').value) || 5;
  settings.rho = parseFloat(document.getElementById('set-rho').value);
  if (isNaN(settings.rho)) settings.rho = -0.08;
  settings.workerUrl = document.getElementById('set-worker-url').value.trim();

  saveSettings();
  updateHeaderBankroll();
  runAnalysis();
  renderJournal();
  alert('Paramètres enregistrés.');
});

document.getElementById('btn-export-json').addEventListener('click', () => {
  const payload = JSON.stringify({ settings, bets, exportedAt: new Date().toISOString() }, null, 2);
  const blob = new Blob([payload], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `quantpitch-backup-${new Date().toISOString().slice(0, 10)}.json`;
  a.click();
  URL.revokeObjectURL(url);
});

document.getElementById('input-import-json').addEventListener('change', (e) => {
  const file = e.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    try {
      const data = JSON.parse(reader.result);
      if (data.settings) settings = { ...DEFAULT_SETTINGS, ...data.settings };
      if (Array.isArray(data.bets)) bets = data.bets;
      saveSettings();
      saveBets();
      hydrateSettingsForm();
      updateHeaderBankroll();
      renderJournal();
      runAnalysis();
      alert('Sauvegarde restaurée.');
    } catch {
      alert('Fichier JSON invalide.');
    }
  };
  reader.readAsText(file);
});

document.getElementById('btn-reset-bets').addEventListener('click', () => {
  if (!confirm('Supprimer tout l’historique des paris ?')) return;
  bets = [];
  saveBets();
  renderJournal();
  updateHeaderBankroll();
});

function hydrateSettingsForm() {
  document.getElementById('set-bankroll').value = settings.bankroll;
  document.getElementById('set-currency').value = settings.currency;
  document.getElementById('set-kelly').value = settings.kellyFraction;
  document.getElementById('set-max-stake').value = settings.maxStakePct;
  document.getElementById('set-rho').value = settings.rho;
  document.getElementById('set-worker-url').value = settings.workerUrl || '';
}

if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('./sw.js').catch(() => {});
  });
}

hydrateSettingsForm();
updateHeaderBankroll();
runAnalysis();
renderJournal();
```
</file>