import {
  Cloud, CloudDrizzle, CloudFog, CloudLightning, CloudRain, CloudSnow, CloudSun, Sun,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { formatNumber, formatTimestamp, freshnessLabels, sourceName } from "../lib/display";
import type { Freshness } from "../lib/weather";

const conditions: [number[], string, LucideIcon][] = [
  [[0], "Ciel dégagé", Sun],
  [[1, 2], "Éclaircies", CloudSun],
  [[3], "Ciel couvert", Cloud],
  [[45, 48], "Brouillard", CloudFog],
  [[51, 53, 55, 56, 57], "Bruine", CloudDrizzle],
  [[61, 63, 65, 66, 67, 80, 81, 82], "Pluie", CloudRain],
  [[71, 73, 75, 77, 85, 86], "Neige", CloudSnow],
  [[95, 96, 99], "Orages", CloudLightning],
];

export function Condition({ code, size = 22, label = false }: { code: number | null; size?: number; label?: boolean }) {
  const [, title, Icon] = conditions.find(([codes]) => code != null && codes.includes(code)) ??
    [[], "Conditions inconnues", Cloud];
  return <span className="condition"><Icon size={size} aria-hidden />{label && <span>{title}</span>}</span>;
}

export function FreshnessBadge({ status, announce = false }: { status: Freshness; announce?: boolean }) {
  return <span className={`freshness freshness-${status}`} role={announce ? "status" : undefined}>{freshnessLabels[status]}</span>;
}

export function Temperature({
  amount, unit = "°C", testId,
}: { amount: number | null; unit?: string; testId?: string }) {
  return (
    <span className="temperature" data-testid={testId}>
      <span>{formatNumber(amount)}</span>
      {amount != null && <span className="temperature-unit">{unit}</span>}
    </span>
  );
}

export function Source({
  source, validAt, timeZone, testId,
}: { source: string | null; validAt: string | null; timeZone?: string; testId?: string }) {
  return (
    <div className="source-line" data-testid={testId}>
      {source && /^https:\/\//.test(source) && <a href={source}>{sourceName(source)}</a>}
      {validAt && <time dateTime={validAt}>Valide le {formatTimestamp(validAt, timeZone)}</time>}
      {!validAt && <span>Horodatage indisponible</span>}
    </div>
  );
}

export function Notice({ children, error = false }: { children: ReactNode; error?: boolean }) {
  return <p className={`notice${error ? " error-notice" : ""}`} role={error ? "status" : undefined}>{children}</p>;
}
