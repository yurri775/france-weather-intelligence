import { expect, test } from "@playwright/test";
import { formatNumber, formatTimestamp } from "../lib/display";
import type { Current } from "../lib/weather";

const apiUrl = process.env.WEATHER_API_URL ?? "http://127.0.0.1:8001";

test("overview and Paris view display the FastAPI measurement", async ({ page, request }) => {
  const response = await request.get(`${apiUrl}/api/v1/weather/current/paris`);
  expect(response.ok()).toBe(true);
  const api: Current = await response.json();
  expect(typeof api.readings?.temperature_2m).toBe("number");
  expect(api.units?.temperature_2m).toBe("°C");
  expect(api.valid_at).toBeTruthy();
  expect(api.source).toBeTruthy();

  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Vue d’ensemble" })).toBeVisible();
  const amount = api.readings?.temperature_2m as number;
  await expect(page.getByTestId("overview-temperature")).toHaveText(`${formatNumber(amount)}°C`);
  await expect(page.getByTestId("overview-source").locator("time")).toHaveAttribute("datetime", api.valid_at!);
  await expect(page.getByRole("region", { name: "Carte des relevés" }).locator(".map-pin")).toHaveCount(20);
  await expect(page.getByRole("region", { name: "Tendance des villes suivies" }).locator("canvas").first()).toBeVisible();

  await page.getByRole("link", { name: "Fiche de Paris" }).click();
  await expect(page).toHaveURL(/\/villes\/paris$/);
  await expect(page.getByRole("heading", { name: "Paris", exact: true })).toBeVisible();
  await expect(page.getByTestId("city-temperature")).toHaveText(`${formatNumber(amount)}°C`);
  const metadata = page.getByTestId("city-source");
  await expect(metadata.getByRole("link", { name: "Open-Meteo" })).toHaveAttribute("href", api.source!);
  await expect(metadata.locator("time")).toHaveAttribute("datetime", api.valid_at!);
  await expect(metadata.locator("time")).toHaveText(`Valide le ${formatTimestamp(api.valid_at!, api.timezone)}`);
  await expect(page.getByRole("region", { name: "Prévisions sur 7 jours" }).locator("li")).toHaveCount(7);
  await expect(page.getByRole("region", { name: "Qualité de l’air" })).toBeVisible();
});

test("mobile search, theme and city navigation are usable", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  const search = page.getByRole("searchbox", { name: "Rechercher une ville ou une région" });
  await search.fill("ORLEANS");
  const list = page.getByRole("region", { name: "Villes suivies" });
  await expect(list.getByRole("link")).toHaveCount(1);
  await expect(list.getByRole("link")).toContainText("Orléans");
  await page.getByRole("button", { name: "Basculer le thème" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await list.getByRole("link").focus();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/villes\/orleans$/);
  await expect(page.getByRole("heading", { name: "Orléans", exact: true })).toBeVisible();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});

test("city comparison and unknown city show the correct states", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Première ville").selectOption("lyon");
  await page.getByLabel("Seconde ville").selectOption("brest");
  await page.getByRole("button", { name: "Comparer", exact: true }).click();
  await expect(page.getByTestId("compare-results").getByRole("link", { name: "Lyon", exact: true })).toBeVisible();
  await expect(page.getByTestId("compare-results").getByRole("link", { name: "Brest", exact: true })).toBeVisible();
  await page.getByLabel("Seconde ville").selectOption("lyon");
  await page.getByRole("button", { name: "Comparer", exact: true }).click();
  await expect(page.getByText("Choisis deux villes distinctes.")).toBeVisible();
  await page.goto("/villes/introuvable");
  await expect(page.getByRole("heading", { name: "Ville introuvable" })).toBeVisible();
});

test("Live Map exposes all city links, temperature and weather layers on desktop and mobile", async ({ page, request }) => {
  const response = await request.get(`${apiUrl}/api/v1/cities?limit=100`);
  expect(response.ok()).toBe(true);
  const { items: cities }: { items: { location_id: string }[] } = await response.json();

  await page.goto("/carte");
  const map = page.getByRole("region", { name: "Carte des relevés" });
  await expect(map).toBeVisible();
  const pins = map.locator(".map-pin");
  await expect(pins).toHaveCount(cities.length);
  const expectedLinks = cities.map((city) => `/villes/${city.location_id}`);
  await expect.poll(() => pins.evaluateAll((elements) => elements.map((element) => element.getAttribute("href"))))
    .toEqual(expectedLinks);
  await expect(map.locator(".map-pin[href='/villes/paris']")).toHaveAttribute("aria-label", /ressenti/);
  await page.getByLabel("Région", { exact: true }).selectOption("Hauts-de-France");
  await expect(map.locator(".map-pin:visible")).toHaveCount(2);
  await page.getByLabel("Indicateur", { exact: true }).selectOption("air");
  await expect(map.locator(".map-pin[href='/villes/lille']")).toHaveAttribute("aria-label", /EAQI/);
  await page.getByRole("button", { name: "Carte locale", exact: true }).click();
  await expect(page.getByLabel("Carte locale des villes suivies")).toBeVisible();
  await expect(map.locator(".map-pin:visible")).toHaveCount(2);
  await page.getByRole("button", { name: "Fonds interactifs", exact: true }).click();
  await page.getByLabel("Région", { exact: true }).selectOption("");
  await page.getByLabel("Indicateur", { exact: true }).selectOption("apparent");
  await expect(map.locator(".map-pin:visible")).toHaveCount(cities.length);
  await expect(page.getByRole("button", { name: "Relief" })).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByRole("button", { name: "Nuages" })).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("button", { name: "Relief" }).click();
  await expect(page.getByRole("button", { name: "Relief" })).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("button", { name: "Satellite" }).click();
  await expect(page.getByRole("button", { name: "Satellite" })).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("button", { name: "Nuages" }).click();
  await expect(page.getByRole("button", { name: "Nuages" })).toHaveAttribute("aria-pressed", "false");
  await page.getByRole("button", { name: "Nuages" }).click();
  await expect(page.getByRole("button", { name: "Nuages" })).toHaveAttribute("aria-pressed", "true");

  const first = pins.first();
  await first.focus();
  await expect(first).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/villes\/[^/]+$/);
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();

  await page.goto("/carte");
  await map.locator(".map-pin[href='/villes/ajaccio']").click();
  await expect(page).toHaveURL(/\/villes\/ajaccio$/);

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/carte");
  await expect(map).toBeVisible();
  await expect(pins).toHaveCount(cities.length);
  await expect.poll(() => pins.evaluateAll((elements) => elements.map((element) => element.getAttribute("href"))))
    .toEqual(expectedLinks);
  await map.locator(".map-pin[href='/villes/lille']").click();
  await expect(page).toHaveURL(/\/villes\/lille$/);
  await page.goto("/carte");
  await pins.nth(19).focus();
  await expect(pins.nth(19)).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/villes\/[^/]+$/);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});
