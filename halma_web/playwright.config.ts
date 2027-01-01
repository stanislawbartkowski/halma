import { defineConfig, devices } from "@playwright/test";

const PORT = 8123;

export default defineConfig({
  testDir: "e2e",
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  reporter: "list",
  use: { ...devices["Desktop Chrome"], baseURL: `http://127.0.0.1:${PORT}`, trace: "retain-on-failure" },
  // The real server, with the built pages and quick opponents
  webServer: {
    command: `uv run --locked --project ../halma-api uvicorn api:app --port ${PORT}`,
    url: `http://127.0.0.1:${PORT}/`,
    env: { HALMA_BOT_PAUSE: "0.05" },
  },
});
