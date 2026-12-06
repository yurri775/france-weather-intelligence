"use client";

import { useSyncExternalStore } from "react";
import { activeTheme, applyTheme, subscribeToTheme } from "../lib/theme";

export function ThemeSelect() {
  const theme = useSyncExternalStore(subscribeToTheme, activeTheme, () => "dark");

  return (
    <label>Thème
      <select value={theme} onChange={(event) => applyTheme(event.target.value === "light" ? "light" : "dark")}>
        <option value="dark">Sombre</option>
        <option value="light">Clair</option>
      </select>
    </label>
  );
}
