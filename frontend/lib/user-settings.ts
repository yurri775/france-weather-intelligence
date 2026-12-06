import { cookies } from "next/headers";
import { defaultUnits, type Units } from "./preferences";

export const settingsCookie = "meteo-preferences";

export interface Preferences extends Units {
  favorite: string;
  autoRefresh: boolean;
}

export async function readPreferences(): Promise<Preferences> {
  const store = await cookies();
  const [temperature, wind, favorite, refresh] = (store.get(settingsCookie)?.value ?? "").split(",");
  return {
    temperature: temperature === "fahrenheit" ? "fahrenheit" : defaultUnits.temperature,
    wind: wind === "mph" ? "mph" : defaultUnits.wind,
    favorite: favorite ?? "",
    autoRefresh: refresh !== "manual",
  };
}
