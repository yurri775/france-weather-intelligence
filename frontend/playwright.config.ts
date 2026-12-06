import { defineConfig, devices } from "@playwright/test";

const baseURL = process.env.DASHBOARD_URL ?? `http://127.0.0.1:${process.env.PORT || "3000"}`;
const outage = Boolean(process.env.WEATHER_OUTAGE_PHASE);

export default defineConfig({
  testDir: "./tests",
  fullyParallel: false,
  workers: 1,
  use: { baseURL },
  ...(outage ? { testMatch: "**/outage.spec.ts" } : { testIgnore: "**/outage.spec.ts" }),
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "mobile", use: { ...devices["Pixel 7"] } },
  ],
  webServer: process.env.DASHBOARD_URL ? undefined : {
    command: "npm run start",
    url: baseURL,
    reuseExistingServer: !outage,
    timeout: 45_000,
  },
});
