const { test, expect } = require('@playwright/test');

test('descriptive analytics interface loads and navigation works', async ({ page }) => {
  const pageErrors = [];
  page.on('pageerror', error => pageErrors.push(error.message));
  await page.goto('/');

  await expect(page.locator('meta[name="viewport"]')).toHaveAttribute('content', 'width=device-width, initial-scale=1.0');
  await expect(page.locator('.bottom-nav .nav-btn')).toHaveCount(2);
  await expect(page.getByRole('button', { name: 'Rencontres' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Clubs' })).toBeVisible();

  await expect.poll(async () => page.locator('#feed-status-label').innerText()).not.toContain('Chargement');

  const bodyText = await page.locator('body').innerText();
  expect(bodyText).not.toMatch(/Kelly|Bankroll|cotes bookmaker|Dixon.Coles|Poisson|probabilit[ée]s de|scores exacts les plus probables|comparaison pré.match/i);

  await page.getByRole('button', { name: 'Clubs' }).click();
  await expect(page.locator('#tab-clubs')).toBeVisible();
  await expect.poll(async () => page.locator('#clubs-league-select option').count()).toBeGreaterThan(1);
  await expect.poll(async () => (await page.locator('#clubs-content').innerText()).trim().length).toBeGreaterThan(0);

  await page.getByRole('button', { name: 'Historique' }).click();
  await expect(page.locator('#clubs-content')).toContainText('Couverture historique');
  await expect(page.locator('#clubs-content')).toContainText('Traçabilité du snapshot');

  await page.getByRole('button', { name: 'Rencontres' }).click();
  const matchSelect = page.locator('#auto-match-select');
  const optionCount = await matchSelect.locator('option').count();
  if (optionCount > 1) {
    await matchSelect.selectOption({ index: 1 });
    await expect(page.locator('#qp-match-details')).toContainText('HISTORIQUE OBSERVÉ');
  }

  const hasHorizontalOverflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth
  );
  expect(hasHorizontalOverflow).toBe(false);
  expect(pageErrors).toEqual([]);
});


test('legacy settlement data is not publicly served and match snapshot is descriptive-only', async ({ request }) => {
  const picksResponse = await request.get('/data/picks_history.json');
  const settlementResponse = await request.get('/data/settlement.json');
  expect(picksResponse.status()).toBe(404);
  expect(settlementResponse.status()).toBe(404);
  expect((await request.get('/archive/legacy/picks_history.json')).status()).toBe(404);
  expect((await request.get('/archive/legacy/settlement.json')).status()).toBe(404);

  const matchesResponse = await request.get('/data/matches.json');
  expect(matchesResponse.ok()).toBeTruthy();
  const payload = await matchesResponse.json();
  expect(Array.isArray(payload.matches)).toBeTruthy();
  expect(payload.matches.length).toBeGreaterThan(0);

  const forbidden = new Set([
    'pick', 'recommended_market', 'probabilities', 'prediction', 'predictions',
    'signal', 'league_rho', 'confidence', 'conf_label', 'elo_diff',
    'home_adj_ppm', 'away_adj_ppm'
  ]);
  const findForbidden = (value, path = '$', found = []) => {
    if (Array.isArray(value)) {
      value.forEach((child, index) => findForbidden(child, `${path}[${index}]`, found));
    } else if (value && typeof value === 'object') {
      Object.entries(value).forEach(([key, child]) => {
        if (forbidden.has(key)) found.push(`${path}.${key}`);
        findForbidden(child, `${path}.${key}`, found);
      });
    }
    return found;
  };
  expect(findForbidden(payload)).toEqual([]);
});