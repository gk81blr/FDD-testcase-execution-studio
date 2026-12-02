import { test, expect } from '@playwright/test';

test('test', async ({ page }) => {
  await page.goto('https://idcs-04dcc52850b84de897b3b89773f6e9e3.identity.oraclecloud.com/');
});