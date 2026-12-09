import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const pages = [
  ["/", "Vue d’ensemble"],
  ["/villes/paris", "Paris"],
  ["/carte", "Live Map"],
  ["/previsions", "Prévisions météo"],
  ["/air", "Qualité de l’air"],
  ["/analyses", "Analyses météo"],
  ["/operations", "Opérations"],
  ["/parametres", "Paramètres"],
];

test.use({ reducedMotion: "reduce" });

for (const [path, heading] of pages) {
  test(`accessible page ${path} in both themes`, async ({ page }) => {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1, name: heading, exact: true })).toBeVisible({ timeout: 15_000 });
    if (path === "/" || path === "/carte") {
      await expect(page.locator(".map-pin").first()).toBeVisible();
    }
    if (path === "/operations") {
      const table = page.getByRole("region", { name: "Compteurs d’ingestion", exact: true });
      await table.focus();
      await expect(table).toBeFocused();
      if (await table.evaluate((element) => element.scrollWidth > element.clientWidth)) {
        await page.keyboard.press("ArrowRight");
        await expect.poll(() => table.evaluate((element) => element.scrollLeft)).toBeGreaterThan(0);
      }
    }
    const themeButton = page.getByRole("button", { name: "Basculer le thème" });
    for (const theme of ["dark", "light"]) {
      if (theme === "light") await themeButton.click();
      await expect(page.locator("html")).toHaveAttribute("data-theme", theme, { timeout: 10_000 });
      const results = await new AxeBuilder({ page })
        .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
        .analyze();
      const violations = results.violations.map(({ id, nodes }) => ({
        id, elements: nodes.map(({ target, failureSummary }) => ({ target, failureSummary })),
      }));
      expect(violations, `${path} · ${theme}`).toEqual([]);
    }
  });
}

test("keyboard users can skip navigation and reach the main content", async ({ page }) => {
  await page.goto("/");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Aller au contenu" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("main")).toBeFocused();
});
