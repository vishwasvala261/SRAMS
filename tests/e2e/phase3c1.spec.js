import { test, expect } from '@playwright/test';
import { mkdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { randomUUID } from 'node:crypto';

const artifactRoot = path.join('D:', 'SRAMS_TEST_TMP', 'phase3c1-artifacts');
const runTag = `run-${new Date().toISOString().replaceAll(':', '-')}`;
const reportDir = path.join(artifactRoot, runTag);
const roadFixture = {
  type: 'Feature', id: 'osm-way-900001',
  properties: { name: 'Fixture Road Preview', osm_identifier: 'way/900001', highway: 'residential', ref: 'TEST-01', validation_status: 'preview_only', validation_warnings: [] },
  geometry: { type: 'LineString', coordinates: [[73.84, 18.50], [73.88, 18.54]] },
};
const transparentPng = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aZ0sAAAAASUVORK5CYII=', 'base64');

let account;
let browserIssues = { consoleErrors: [], pageErrors: [], failedRequests: [], externalRequestsBlocked: [], appApiFailures: [] };

test.beforeAll(async ({ request }) => {
  await mkdir(reportDir, { recursive: true });
  const password = `E2e!${randomUUID()}Aa9`;
  const registration = await request.post('/api/departments/register', {
    data: {
      state_id: '27', district_id: '490', governing_body_type: 'MUNICIPAL_CORPORATION', governing_body_id: '251530',
      department_name: `Phase 3C1 E2E ${randomUUID().slice(0, 8)}`, department_head: 'Local E2E Officer',
      official_email: `phase3c1-${randomUUID()}@example.invalid`, contact_number: '02025501000', password, confirm_password: password,
    },
  });
  expect(registration.status()).toBe(201);
  const data = await registration.json();
  account = { departmentId: data.department.department_id, adminId: data.administrators[0].administration_id, password };
});

test.beforeEach(async ({ page }) => {
  page.on('console', (msg) => { if (msg.type() === 'error') browserIssues.consoleErrors.push(msg.text()); });
  page.on('pageerror', (error) => browserIssues.pageErrors.push({ message: error.message, stack: error.stack }));
  page.on('requestfailed', (request) => browserIssues.failedRequests.push({ url: request.url(), error: request.failure()?.errorText || 'failed' }));
  page.on('response', (response) => {
    const url = response.url();
    if (url.includes('/api/') && response.status() >= 400) browserIssues.appApiFailures.push({ url, status: response.status() });
  });
  await page.route('**/*', async (route) => {
    const requestUrl = new URL(route.request().url());
    if (['127.0.0.1', 'localhost'].includes(requestUrl.hostname)) return route.continue();
    browserIssues.externalRequestsBlocked.push(requestUrl.origin);
    if (requestUrl.pathname.endsWith('.png') || requestUrl.pathname.includes('/tile/')) {
      return route.fulfill({ status: 200, contentType: 'image/png', body: transparentPng });
    }
    return route.fulfill({ status: 204, body: '' });
  });
  await page.route('**/api/v1/osm/roads/search**', async (route) => route.fulfill({
    status: 200, contentType: 'application/json',
    body: JSON.stringify({ success: true, data: { features: [roadFixture], places: [{ lat: '18.5204', lon: '73.8567', display_name: 'Fixture Pune' }] } }),
  }));
  await page.route('**/api/v1/inspection-locations/search**', async (route) => route.fulfill({
    status: 200, contentType: 'application/json',
    body: JSON.stringify({ success: true, data: { items: [], fallback_status: 'not_configured' } }),
  }));
  await page.route('**/api/v1/inspection-locations/validate', async (route) => route.fulfill({
    status: 200, contentType: 'application/json',
    body: JSON.stringify({ success: true, data: { valid: true, admin_region_id: 'fixture-region', admin_region_name: 'Fixture jurisdiction', latitude: 18.5204, longitude: 73.8567, location_match_status: 'unmatched' } }),
  }));
  await page.route('**/api/v1/road-segments/nearest**', async (route) => route.fulfill({
    status: 200, contentType: 'application/json',
    body: JSON.stringify({ success: true, data: { matched: false, status: 'unmatched', segment: null, road_id: null, distance_m: null } }),
  }));
});

test.afterAll(async () => {
  await writeFile(path.join(reportDir, 'browser-issues.json'), JSON.stringify(browserIssues, null, 2));
});

test('real Edge browser renders the app, admin flows, GIS and citizen evidence at target viewports', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/');
  await expect(page.locator('body')).toContainText(/Smart Road|Road Asset|SRAMS/i);
  await page.screenshot({ path: path.join(reportDir, 'home-desktop-1440x900.png'), fullPage: true });

  await page.goto('/admin/dashboard');
  await expect(page.getByRole('heading', { name: /Administration Sign-In/i })).toBeVisible();
  await page.locator('#login-department-id').fill('INVALID-E2E');
  await page.locator('#login-administration-id').fill('INVALID-E2E');
  await page.locator('#login-password').fill('Invalid!Passw0rd');
  await page.getByRole('button', { name: /Sign In|Login/i }).click();
  await expect(page.getByRole('alert')).toBeVisible();
  await page.getByLabel(/Department ID/i).fill(account.departmentId);
  await page.getByLabel(/Administration ID/i).fill(account.adminId);
  await page.locator('#login-password').fill(account.password);
  await page.getByRole('button', { name: /Sign In|Login/i }).click();
  await expect(page).toHaveURL(/admin\/portal/);
  await page.goto('/admin/dashboard');
  await expect(page.getByRole('heading', { name: /Road Condition & Maintenance Priority Dashboard/i })).toBeVisible();

  for (const viewport of [
    { name: 'desktop', width: 1440, height: 900 },
    { name: 'tablet', width: 768, height: 1024 },
    { name: 'mobile', width: 390, height: 844 },
  ]) {
    await page.setViewportSize({ width: viewport.width, height: viewport.height });
    await page.waitForTimeout(250);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
    expect(overflow, `${viewport.name} dashboard horizontal overflow`).toBe(false);
    await expect(page.locator('main').first()).toBeVisible();
    await page.screenshot({ path: path.join(reportDir, `dashboard-${viewport.name}-${viewport.width}x${viewport.height}.png`), fullPage: true });
  }
  await page.reload();
  await expect(page.getByRole('heading', { name: /Road Condition & Maintenance Priority Dashboard/i })).toBeVisible();

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto('/admin/inspections/new');
  await expect(page.locator('#schedule-inspection-page-heading')).toBeVisible();
  await page.getByTestId('schedule-inspection-submit-btn').click();
  await expect(page.getByTestId('schedule-inspection-banner')).toContainText(/correct the highlighted fields/i);
  await expect(page.getByText('Road ID is required.')).toBeVisible();
  await page.getByRole('button', { name: /Choose inspection location on map/i }).click();
  const picker = page.getByRole('dialog', { name: /Select Inspection Location/i });
  await expect(picker).toBeVisible();
  await page.getByLabel(/Search an Indian road/i).fill('Pune fixture road');
  await picker.getByRole('button', { name: 'Search' }).click();
  const previewPath = picker.locator('.leaflet-overlay-pane path[stroke="#f97316"]');
  await expect(previewPath.first()).toBeVisible({ timeout: 15000 });
  expect(await previewPath.first().getAttribute('stroke-dasharray')).toBe('7 5');
  await page.screenshot({ path: path.join(reportDir, 'inspection-osm-preview-desktop.png'), fullPage: true });
  const map = picker.locator('.leaflet-container').first();
  const mapBox = await map.boundingBox();
  expect(mapBox && mapBox.width > 100 && mapBox.height > 100).toBeTruthy();
  const validationResponse = page.waitForResponse(
    (response) => response.url().includes('/api/v1/inspection-locations/validate') && response.request().method() === 'POST',
    { timeout: 15000 }
  );
  await map.click({ position: { x: mapBox.width * 0.1, y: mapBox.height * 0.1 } });
  expect((await validationResponse).status()).toBe(200);
  await expect(picker.locator('[data-status="unmatched"]')).toBeVisible({ timeout: 15000 });
  await expect(picker).toContainText('Road ID—');
  await expect(picker).toContainText('Segment—');
  await picker.getByLabel(/I confirm this target has no verified road match/i).check();
  await picker.getByRole('button', { name: 'Confirm Location' }).click();
  await expect(page.getByText(/Manual pin — no verified road match/i)).toBeVisible();
  await page.getByRole('button', { name: /Schedule Inspection/i }).last().click().catch(() => {});
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({ path: path.join(reportDir, 'inspection-schedule-mobile-390x844.png'), fullPage: true });

  await page.goto('/gis');
  await expect(page.locator('.leaflet-container').first()).toBeVisible({ timeout: 20000 });
  await expect(page.getByRole('button', { name: /Report Road Damage/i })).toBeVisible();
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.screenshot({ path: path.join(reportDir, 'gis-desktop-1440x900.png'), fullPage: true });
  for (const viewport of [{ name: 'tablet', width: 768, height: 1024 }, { name: 'mobile', width: 390, height: 844 }]) {
    await page.setViewportSize({ width: viewport.width, height: viewport.height });
    await page.waitForTimeout(250);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
    expect(overflow, `${viewport.name} GIS horizontal overflow`).toBe(false);
    await expect(page.locator('.leaflet-container').first()).toBeVisible();
    await page.screenshot({ path: path.join(reportDir, `gis-${viewport.name}-${viewport.width}x${viewport.height}.png`), fullPage: true });
  }
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.getByRole('button', { name: /Report Road Damage/i }).click();
  const reportForm = page.locator('.gis-report-composer');
  await expect(reportForm).toBeVisible();
  const imagePath = path.join(reportDir, 'synthetic-road-fixture.png');
  await writeFile(imagePath, transparentPng);
  const upload = reportForm.locator('input[type="file"]');
  await upload.setInputFiles({ name: 'not-an-image.txt', mimeType: 'text/plain', buffer: Buffer.from('invalid fixture') });
  await expect(reportForm).toContainText(/Unsupported photo format/i);
  await upload.setInputFiles({ name: 'synthetic-road-fixture.png', mimeType: 'image/png', buffer: transparentPng });
  await reportForm.locator('input[type="number"]').nth(0).fill('18.5204');
  await reportForm.locator('input[type="number"]').nth(1).fill('73.8567');
  let reportAttempt = 0;
  await page.route('**/api/v1/reports', async (route) => {
    reportAttempt += 1;
    if (reportAttempt === 1) {
      return route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ success: false, error: { message: 'Mocked inference failure' } }) });
    }
    await new Promise((resolve) => setTimeout(resolve, 1500));
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ success: true, data: {
      report_id: 'fixture-only-12345678', segment_id: null, issue_type: 'pothole', matching_status: 'unmatched', privacy_status: 'not_required',
      duplicate_group_id: 'fixture-group-only', duplicate_of_report_id: null, match_distance_m: null, processed_image_storage_key: null,
      ai_status: 'mocked_fixture_response', ai_model_version: 'E2E fixture only', ai_detections: [],
    } }) });
  });
  await reportForm.getByRole('button', { name: 'Submit Citizen Report' }).click();
  await expect(reportForm).toContainText('Mocked inference failure');
  await reportForm.getByRole('button', { name: 'Submit Citizen Report' }).click();
  await expect(reportForm.getByRole('button', { name: /Submitting Report/i })).toBeVisible();
  await expect(reportForm).toContainText(/AI Analysis \(E2E fixture only\): mocked_fixture_response/);
  await page.screenshot({ path: path.join(reportDir, 'citizen-ai-fixture-response.png'), fullPage: true });

  await page.goto('/admin/dashboard');
  await expect(page.getByRole('heading', { name: /Road Condition & Maintenance Priority Dashboard/i })).toBeVisible();
  await page.getByRole('button', { name: 'Administrator profile menu' }).click();
  await page.getByTestId('dashboard-logout-btn').click();
  await expect(page).toHaveURL(/admin\/login/);

});
