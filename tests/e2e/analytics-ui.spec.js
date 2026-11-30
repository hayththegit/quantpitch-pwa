const { test, expect } = require('@playwright/test');

test('analytics interface loads and navigation works', async ({ page }) => {
  const pageErrors = [];
  page.on('pageerror', error => pageErrors.push(error.message));
  await page.goto('/');

  await expect(page.locator('meta[name="viewport"]')).toHaveAttribute('content', 'width=device-width, initial-scale=1.0');
  await expect(page.locator('.bottom-nav .nav-btn')).toHaveCount(3);
  await expect(page.getByRole('button', { name: 'Analyse' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Clubs' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Réglages' })).toBeVisible();

  await expect.poll(async () => {
    return page.locator('#feed-status-label').innerText();
  }).not.toContain('Chargement');

  const navText = await page.locator('.bottom-nav').innerText();
  expect(navText).not.toMatch(/Value|Bankroll|Journal/i);

  await page.getByRole('button', { name: 'Analyse' }).click();
  await expect(page.locator('#tab-analyze')).toBeVisible();

  await page.getByRole('button', { name: 'Clubs' }).click();
  await expect(page.locator('#tab-clubs')).toBeVisible();
  await expect.poll(async () => {
    return page.locator('#clubs-league-select option').count();
  }).toBeGreaterThan(1);
  await expect.poll(async () => {
    return (await page.locator('#clubs-content').innerText()).trim().length;
  }).toBeGreaterThan(0);

  await page.getByRole('button', { name: 'Réglages' }).click();
  await expect(page.locator('#tab-settings')).toBeVisible();
  await expect(page.locator('#set-rho')).toBeVisible();

  const hasHorizontalOverflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth
  );
  expect(hasHorizontalOverflow).toBe(false);
  expect(pageErrors).toEqual([]);
});
