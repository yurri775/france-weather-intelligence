import { expect, test } from "@playwright/test";
import { formatNumber, reading } from "../lib/display";
import type { Current } from "../lib/weather";

const phase = process.env.WEATHER_OUTAGE_PHASE;
const api = process.env.WEATHER_API_URL;

// Controlled readings for the available, stale and recovered phases.
const samples = {
  fresh: { temperature: 7.8, apparent: 4.5, status: "fresh" },
  stale: { temperature: 7.8, apparent: 4.5, status: "stale" },
  recovered: { temperature: 9.2, apparent: 5.8, status: "fresh" },
} as const;

test("the retained weather sample has the expected freshness on screen", async ({ page, request }) => {
  if (!api || !phase || !(phase in samples)) {
    throw new Error("Run the outage test with scripts/check-weather-outage.py");
  }
  const sample = samples[phase as keyof typeof samples];

  const response = await request.get(`${api}/api/v1/weather/current/paris`);
  expect(response.ok()).toBe(true);
  const current: Current = await response.json();
  expect(current.status).toBe(sample.status);
  expect(reading(current.readings, "temperature_2m")).toBe(sample.temperature);
  expect(reading(current.readings, "apparent_temperature")).toBe(sample.apparent);
  expect(current.valid_at).toBeTruthy();
  const badge = phase === "stale" ? "Relevé ancien" : "À jour";

  await page.goto("/");
  const overview = page.getByRole("region", { name: "Paris", exact: true });
  await expect(overview.getByRole("status")).toHaveText(badge);
  await expect(overview.getByTestId("overview-temperature")).toHaveText(`${formatNumber(sample.temperature)}°C`);
  await expect(overview.getByTestId("overview-source").locator("time")).toHaveAttribute("datetime", current.valid_at!);
  await overview.getByRole("link", { name: "Fiche de Paris" }).click();

  const conditions = page.getByRole("region", { name: "Conditions actuelles à Paris" });
  await expect(conditions.getByRole("status")).toHaveText(badge);
  await expect(conditions.getByTestId("city-temperature")).toHaveText(`${formatNumber(sample.temperature)}°C`);
  await expect(page.getByTestId("city-source").locator("time")).toHaveAttribute("datetime", current.valid_at!);
  await expect(page.getByRole("region", { name: "Détail du relevé" }).getByText(
    `${formatNumber(sample.apparent)} °C`, { exact: true },
  )).toBeVisible();
});
