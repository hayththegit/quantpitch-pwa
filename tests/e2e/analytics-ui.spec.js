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
  await expect.poll(async () => page.locator('#auto-match-select option').count()).toBeGreaterThan(1);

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
