export type Theme = "dark" | "light";

const themeKey = "meteo-intelligence-theme";
const themeEvent = "meteo-theme-change";

export function storedTheme(): Theme {
  try {
    return localStorage.getItem(themeKey) === "light" ? "light" : "dark";
  } catch {
    return "dark";
  }
}

export function activeTheme(): Theme {
  return document.documentElement.dataset.theme === "light" ? "light" : "dark";
}

export function applyTheme(theme: Theme) {
  document.documentElement.dataset.theme = theme;
  try {
    localStorage.setItem(themeKey, theme);
  } catch {
    // The change stays visible for this visit.
  }
  window.dispatchEvent(new Event(themeEvent));
}

export function subscribeToTheme(listener: () => void) {
  window.addEventListener(themeEvent, listener);
  return () => window.removeEventListener(themeEvent, listener);
}
