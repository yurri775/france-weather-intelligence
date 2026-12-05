import { defineConfig } from "@playwright/test";

const baseURL = process.env.DASHBOARD_URL ?? "http://127.0.0.1:3000";

export default defineConfig({
  testDir: "./tests",
  fullyParallel: false,
  workers: 1,
  use: { baseURL },
  webServer: process.env.DASHBOARD_URL ? undefined : {
    command: "npm run start",
    url: baseURL,
    reuseExistingServer: true,
    timeout: 45_000,
  },
});
