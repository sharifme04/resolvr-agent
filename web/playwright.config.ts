import { defineConfig, devices } from "@playwright/test";

const WEB = "http://127.0.0.1:3100";
const API = "http://127.0.0.1:8100";

/** Its own ports, so the tests can run while the app is open for development. */
export default defineConfig({
  testDir: "tests/browser",
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  reporter: "list",
  timeout: 20_000,
  use: {
    baseURL: WEB,
    locale: "en-US",
    screenshot: "only-on-failure",
    // On a developer's machine the installed Chrome is used; CI installs Chromium.
    ...(process.env.CI ? devices["Desktop Chrome"] : { channel: "chrome" }),
  },
  webServer: [
    {
      command:
        "uv run uvicorn --factory tests.support.browser_app:create_browser_app --port 8100",
      cwd: "../backend",
      env: {
        RESOLVR_WEB_ORIGIN: WEB,
        // All tests come from one address.
        RESOLVR_SANDBOXES_PER_HOUR: "1000",
        RESOLVR_CHANGES_PER_MINUTE: "1000",
      },
      url: `${API}/v1/health/ready`,
    },
    {
      command: "pnpm start --hostname 127.0.0.1 --port 3100",
      env: { RESOLVR_API_ORIGIN: API },
      url: WEB,
    },
  ],
});
