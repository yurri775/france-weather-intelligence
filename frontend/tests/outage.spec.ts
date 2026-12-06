import { expect, test } from "@playwright/test";
import { formatNumber, reading } from "../lib/display";
import type { Current } from "../lib/weather";

const phase = process.env.WEATHER_OUTAGE_PHASE;
const api = process.env.WEATHER_API_URL;

test("the retained weather sample has the expected freshness on screen", async ({ page, request }) => {
  if (!api || (phase !== "fresh" && phase !== "stale")) {
    throw new Error("Run the outage test with scripts/check-weather-outage.py");
  }

  const response = await request.get(`${api}/api/v1/weather/current/paris`);
  expect(response.ok()).toBe(true);
  const current: Current = await response.json();
  expect(current.status).toBe(phase);
  expect(reading(current.readings, "temperature_2m")).toBe(7.8);
  expect(reading(current.readings, "apparent_temperature")).toBe(4.5);
  expect(current.valid_at).toBeTruthy();
  const badge = phase === "stale" ? "Relevé ancien" : "À jour";

  await page.goto("/");
  const overview = page.getByRole("region", { name: "Paris", exact: true });
  await expect(overview.getByRole("status").getByText(badge, { exact: true })).toBeVisible();
  await expect(overview.getByTestId("overview-temperature")).toHaveText(`${formatNumber(7.8)}°C`);
  await expect(overview.getByTestId("overview-source").locator("time")).toHaveAttribute("datetime", current.valid_at!);
  await overview.getByRole("link", { name: "Fiche de Paris" }).click();

  const conditions = page.getByRole("region", { name: "Conditions actuelles à Paris" });
  await expect(conditions.getByRole("status").getByText(badge, { exact: true })).toBeVisible();
  await expect(conditions.getByTestId("city-temperature")).toHaveText(`${formatNumber(7.8)}°C`);
  await expect(page.getByTestId("city-source").locator("time")).toHaveAttribute("datetime", current.valid_at!);
  await expect(page.getByRole("region", { name: "Détail du relevé" }).getByText("4,5 °C", { exact: true })).toBeVisible();
});
