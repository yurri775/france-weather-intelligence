import { expect, test } from "@playwright/test";
import { airCategories, formatDay, formatNumber, formatTimestamp, reading } from "../lib/display";
import type {
  AirDetails, AirQualityPage, Current, Forecast, NationalDay, RegionalDay, WeatherExtreme,
} from "../lib/weather";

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
  const list = page.getByRole("region", { name: "Villes suivies", exact: true });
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

test("forecast page periods start at the current hour and match the weather API", async ({ page, request }) => {
  const response = await request.get(`${apiUrl}/api/v1/weather/forecast/paris`);
  expect(response.ok()).toBe(true);
  const forecast: Forecast = await response.json();

  for (const period of [24, 48, 168]) {
    const start = new Date();
    start.setUTCMinutes(0, 0, 0);
    const end = start.getTime() + period * 3_600_000;
    const points = forecast.hourly.filter((point) => {
      const time = Date.parse(point.valid_at);
      return time >= start.getTime() && time < end;
    });

    await page.goto(`/previsions?ville=paris&heures=${period}`);
    await expect(page.getByRole("heading", { name: "Prévisions météo" })).toBeVisible();
    await expect(page.getByLabel("Période horaire")).toHaveValue(String(period));
    const today = new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Paris" }).format(start);
    const expectedDays = forecast.daily.filter((day) => day.local_date >= today);
    const daily = page.locator(".forecast-details time");
    await expect(daily).toHaveCount(expectedDays.length);
    for (const [index, day] of expectedDays.entries()) {
      await expect(daily.nth(index)).toHaveAttribute("datetime", day.local_date);
    }
    if (points.length < period) {
      await expect(page.getByText(`${points.length} échéances disponibles sur ${period}.`)).toBeVisible();
    }
    const chart = page.locator(".page-chart-panel .chart-data").first();
    if (points.some((point) => reading(point.readings, "temperature_2m") !== null)) {
      await chart.locator("summary").click();
      const rows = chart.locator("tbody tr");
      await expect(rows).toHaveCount(points.length);
      const firstPoint = points[0];
      await expect(rows.first()).toContainText(formatTimestamp(firstPoint.valid_at));
      await expect(rows.first()).toContainText(formatNumber(reading(firstPoint.readings, "temperature_2m")));
      await expect(rows.last()).toContainText(formatTimestamp(points.at(-1)!.valid_at));
    } else {
      await expect(page.getByText("Aucune valeur de température disponible sur cette période.")).toBeVisible();
    }
  }

  await page.goto("/previsions?ville=inconnue&heures=12");
  await expect(page.getByText("Ville inconnue : sélectionne une ville du registre.")).toBeVisible();
  await expect(page.getByText("Période inconnue : sélectionne 24 h, 48 h ou 7 jours.")).toBeVisible();
});

test("air quality ranking, categories and hourly trend match the API", async ({ page, request }) => {
  const [listResponse, detailResponse] = await Promise.all([
    request.get(`${apiUrl}/api/v1/air-quality?limit=100`),
    request.get(`${apiUrl}/api/v1/air-quality/paris`),
  ]);
  expect(listResponse.ok()).toBe(true);
  expect(detailResponse.ok()).toBe(true);
  const air: AirQualityPage = await listResponse.json();
  const details: AirDetails = await detailResponse.json();

  await page.goto("/air?ville=paris");
  await expect(page.getByRole("heading", { name: "Qualité de l’air" })).toBeVisible();
  const ranking = page.getByTestId("air-ranking");
  await expect(ranking.locator("tbody tr")).toHaveCount(air.total);
  const indexedCities = air.items.filter((item) =>
    item.status === "fresh" && reading(item.current?.readings, "european_aqi") !== null,
  );
  const aqiCount = page.locator(".stat-card").filter({ hasText: "Villes avec un EAQI récent" });
  await expect(aqiCount.locator(".stat-value")).toHaveText(String(indexedCities.length));
  const parisRow = ranking.locator("tbody tr").filter({ hasText: "Paris" });
  await expect(parisRow).toContainText(airCategories[
    air.items.find((item) => item.location_id === "paris")?.current?.european_aqi_category ?? ""
  ] ?? "Indice indisponible");
  await expect(page.getByRole("heading", { name: "Paris · tendance horaire" })).toBeVisible();
  if (details.current) {
    await expect(page.locator(".trend-value strong").last())
      .toContainText(formatNumber(reading(details.current.readings, "european_aqi")));
  }
  const chart = page.locator(".page-chart-panel .chart-data");
  await chart.locator("summary").click();
  await expect(chart.locator("tbody tr")).toHaveCount(details.hourly.length);
});

test("analytics periods end at the latest archive day and preserve gaps", async ({ page, request }) => {
  const region = "Île-de-France";
  const archive = await request.get(`${apiUrl}/api/v1/analytics/availability`);
  expect(archive.ok()).toBe(true);
  const { latest_day: end }: { latest_day: string | null } = await archive.json();
  if (end === null) {
    await page.goto("/analyses");
    await expect(page.getByText("Aucune journée dans l’archive ERA5.")).toBeVisible();
    return;
  }

  for (const days of [1, 7, 30]) {
    const first = new Date(`${end}T00:00:00Z`);
    first.setUTCDate(first.getUTCDate() - days + 1);
    const period = { start: first.toISOString().slice(0, 10), end };
    const queries = ["/national?", "/regional?", "/extremes?"].map((path) =>
      `${apiUrl}/api/v1/analytics${path}${new URLSearchParams(path === "/regional?" ? { ...period, region } : period)}`,
    );
    const [nationalResponse, regionalResponse, extremesResponse] = await Promise.all(queries.map((url) => request.get(url)));
    expect(nationalResponse.ok()).toBe(true);
    expect(regionalResponse.ok()).toBe(true);
    expect(extremesResponse.ok()).toBe(true);
    const national: NationalDay[] = await nationalResponse.json();
    const regional: RegionalDay[] = await regionalResponse.json();
    const extremes: WeatherExtreme[] = await extremesResponse.json();

    await page.goto(`/analyses?periode=${days}&region=${encodeURIComponent(region)}`);
    await expect(page.getByRole("heading", { name: "Analyses météo" })).toBeVisible();
    await expect(page.getByLabel("Période historique")).toHaveValue(String(days));
    await expect(page.getByLabel("Région")).toHaveValue(region);
    await expect(page.getByText(`Période ERA5 du ${formatDay(period.start)} au ${formatDay(end)}.`)).toBeVisible();

    for (const [sectionId, data, emptyMessage] of [
      ["titre-national", national, "Aucune donnée nationale sur cette période."],
      ["titre-regional", regional, "Aucune donnée régionale sur cette période."],
    ] as const) {
      const section = page.locator(`[aria-labelledby="${sectionId}"]`);
      if (data.length === 0) {
        await expect(section.getByText(emptyMessage)).toBeVisible();
        continue;
      }
      if (data.length < days) {
        await expect(section.getByText(
          `Couverture partielle : ${data.length} journée${data.length > 1 ? "s" : ""} sur ${days}.`,
        )).toBeVisible();
      }
      await section.locator("summary").click();
      const rows = section.locator("tbody tr");
      await expect(rows).toHaveCount(days);
      const expected = new Map(data.map((row) => [row.local_date, row.mean_temperature_c]));
      for (let index = 0; index < days; index++) {
        const date = new Date(first);
        date.setUTCDate(first.getUTCDate() + index);
        const key = date.toISOString().slice(0, 10);
        await expect(rows.nth(index).locator("th")).toHaveText(formatDay(key));
        await expect(rows.nth(index).locator("td")).toContainText(formatNumber(expected.get(key)));
      }
    }

    const latestExtremes = extremes.filter((item) => item.scope === "national" && item.local_date === end);
    await expect(page.locator(".extreme-list article")).toHaveCount(latestExtremes.length);
    for (const extreme of latestExtremes) {
      const type = extreme.extreme === "coldest" ? "La plus froide" : "La plus chaude";
      const row = page.locator(".extreme-list article").filter({ hasText: type })
        .filter({ has: page.getByText(extreme.city, { exact: true }) });
      await expect(row).toContainText(formatNumber(extreme.temperature_c));
    }
  }
});

test("preferences persist and apply to the overview, city, forecasts and map", async ({ page, request }) => {
  const response = await request.get(`${apiUrl}/api/v1/weather/current/lyon`);
  expect(response.ok()).toBe(true);
  const city: Current = await response.json();
  const temperature = reading(city.readings, "temperature_2m");
  const wind = reading(city.readings, "wind_speed_10m");
  expect(temperature).not.toBeNull();
  expect(wind).not.toBeNull();

  await page.goto("/");
  await page.getByRole("link", { name: "Paramètres" }).click();
  await page.getByRole("combobox", { name: "Thème", exact: true }).selectOption("light");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await page.getByRole("combobox", { name: "Température", exact: true }).selectOption("fahrenheit");
  await page.getByRole("combobox", { name: "Vitesse du vent", exact: true }).selectOption("mph");
  await page.getByRole("combobox", { name: "Ville favorite", exact: true }).selectOption("lyon");
  await page.getByRole("combobox", { name: "Actualisation des données", exact: true }).selectOption("manual");
  await page.getByRole("button", { name: "Enregistrer" }).click();
  await expect(page.getByRole("status")).toHaveText("Préférences enregistrées.");
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await page.reload();
  await expect(page.getByRole("combobox", { name: "Thème", exact: true })).toHaveValue("light");
  await expect(page.getByRole("combobox", { name: "Température", exact: true })).toHaveValue("fahrenheit");
  await expect(page.getByRole("combobox", { name: "Vitesse du vent", exact: true })).toHaveValue("mph");
  await expect(page.getByRole("combobox", { name: "Ville favorite", exact: true })).toHaveValue("lyon");
  await expect(page.getByRole("combobox", { name: "Actualisation des données", exact: true })).toHaveValue("manual");

  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Lyon", exact: true })).toBeVisible();
  const formattedTemperature = `${formatNumber(temperature! * 9 / 5 + 32)}°F`;
  await expect(page.getByTestId("overview-temperature")).toHaveText(formattedTemperature);
  await page.getByRole("link", { name: "Fiche · Lyon" }).click();
  await expect(page.getByTestId("city-temperature")).toHaveText(formattedTemperature);
  const windRow = page.getByRole("region", { name: "Détail du relevé" }).getByText("Vent", { exact: true }).locator("..");
  await expect(windRow).toContainText(`${formatNumber(wind! / 1.609344)} mph`);

  await page.goto("/previsions");
  await expect(page.getByRole("combobox", { name: "Ville", exact: true })).toHaveValue("lyon");
  await expect(page.getByRole("region", { name: "Prévisions quotidiennes" }).locator(".forecast-wind").first()).toContainText("mph");
  await page.goto("/air");
  await expect(page.getByRole("combobox", { name: "Ville détaillée", exact: true })).toHaveValue("lyon");
  await page.goto("/carte");
  await expect(page.getByRole("region", { name: "Carte des relevés" }).locator(".map-pin").filter({ hasText: "Lyon" }).first())
    .toHaveAttribute("aria-label", /Lyon.*°F/);
});

test("operations displays recorded pipeline metrics and freshness", async ({ page, request }) => {
  const [pipelineResponse, freshnessResponse] = await Promise.all([
    request.get(`${apiUrl}/api/v1/pipeline/status`),
    request.get(`${apiUrl}/api/v1/data/freshness?limit=100`),
  ]);
  expect(pipelineResponse.ok()).toBe(true);
  expect(freshnessResponse.ok()).toBe(true);
  const { pipelines } = await pipelineResponse.json();
  const { total, counts, items } = await freshnessResponse.json();
  await page.goto("/operations");
  await expect(page.getByRole("heading", { name: "Opérations", exact: true })).toBeVisible();
  const collections = page.getByRole("region", { name: "Dernières collectes" });
  await expect(collections.locator("tbody tr")).toHaveCount(pipelines.length);
  for (const run of pipelines) {
    const row = collections.getByRole("row").filter({ has: page.getByRole("rowheader", { name: run.pipeline_name, exact: true }) });
    const data = row.getByRole("cell");
    await expect(data.nth(1).locator("time")).toHaveAttribute("datetime", run.started_at);
    if (run.status !== "running" && run.duration_seconds !== null) {
      await expect(data.nth(2)).toHaveText(`${formatNumber(run.duration_seconds)} s`);
    }
    await expect(data.nth(3)).toHaveText(formatNumber(run.records_received));
    await expect(data.nth(4)).toHaveText(formatNumber(run.records_inserted));
    await expect(data.nth(7)).toHaveText(formatNumber(run.error_count));
  }
  const freshness = page.getByRole("region", { name: "Fraîcheur par ville et par source" });
  await expect(freshness.locator("tbody tr")).toHaveCount(total);
  await expect(freshness.locator(".ops-counts")).toContainText(`${counts.fresh} à jour`);
  const sample = items.find((item: { data_at: string | null }) => item.data_at);
  expect(sample).toBeTruthy();
  await expect(freshness.getByRole("row").filter({
    has: page.locator(`time[datetime="${sample.data_at}"]`),
  }).first()).toBeAttached();

  const airflow = page.getByRole("region", { name: "DAG Airflow" });
  await expect(airflow.getByRole("link", { name: "Ouvrir Airflow" })).toBeVisible();
  if (process.env.AIRFLOW_READ_USER && process.env.AIRFLOW_READ_PASSWORD) {
    await expect(airflow.locator("tbody tr")).toHaveCount(6);
    await expect(airflow.getByText("Dernière validation dbt")).toBeVisible();
    await expect(airflow.getByRole("link", { name: "Détail de l’exécution dans Airflow" })).toBeVisible();
  }
});
