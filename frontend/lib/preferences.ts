import { formatValue } from "./display";

export interface Units {
  temperature: "celsius" | "fahrenheit";
  wind: "kmh" | "mph";
}

export const defaultUnits: Units = { temperature: "celsius", wind: "kmh" };

export function displayUnit(unit: string, units: Units) {
  if ((unit === "°C" || unit === "°") && units.temperature === "fahrenheit") return "°F";
  if (unit === "km/h" && units.wind === "mph") return "mph";
  return unit;
}

export function displayNumber(value: number | null | undefined, unit: string, units: Units) {
  if (value == null) return null;
  switch (displayUnit(unit, units)) {
    case "°F": return unit === "°F" ? value : value * 9 / 5 + 32;
    case "mph": return unit === "mph" ? value : value / 1.609344;
    default: return value;
  }
}

export function formatMeasure(value: number | null | undefined, unit: string, units: Units) {
  return formatValue(displayNumber(value, unit, units), displayUnit(unit, units));
}
