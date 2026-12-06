"use client";

import { LineChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import { init, use as registerCharts } from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { useEffect, useRef } from "react";
import { formatValue } from "../lib/display";
import { displayNumber, displayUnit, type Units } from "../lib/preferences";

registerCharts([LineChart, GridComponent, TooltipComponent, CanvasRenderer]);

export interface TemperaturePoint {
  label: string;
  temperature: number | null;
}

export interface MetricPoint {
  label: string;
  value: number | null;
}

export function MetricChart({
  points, label, metric, unit,
}: { points: MetricPoint[]; label: string; metric: string; unit: string }) {
  const host = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const element = host.current;
    if (!element) return;
    const chart = init(element);

    function draw() {
      const styles = getComputedStyle(element!);
      const muted = styles.getPropertyValue("--muted").trim();
      const border = styles.getPropertyValue("--line").trim();
      const accent = styles.getPropertyValue("--accent").trim();
      const surface = styles.getPropertyValue("--panel").trim();
      chart.setOption({
        animation: false,
        grid: { top: 16, bottom: 32, left: 47, right: 12 },
        tooltip: { trigger: "axis", backgroundColor: surface, borderColor: border, textStyle: { color: muted },
          valueFormatter: (value: string | number) => typeof value === "number" ? formatValue(value, unit) : "—" },
        xAxis: {
          type: "category", boundaryGap: false, data: points.map((point) => point.label),
          axisTick: { show: false }, axisLabel: { color: muted, hideOverlap: true, fontSize: 13 },
          axisLine: { lineStyle: { color: border } },
        },
        yAxis: {
          type: "value", scale: true, splitNumber: 4,
          axisLabel: { color: muted, formatter: (value: number) => formatValue(value, unit), fontSize: 13 },
          splitLine: { lineStyle: { color: border, type: "dashed" } },
        },
        series: [{
          type: "line", connectNulls: false, data: points.map((point) => point.value),
          lineStyle: { color: accent, width: 3 },
          itemStyle: { color: accent }, symbolSize: 7,
          showSymbol: points.length <= 8 || points.some((point) => point.value === null),
          areaStyle: { color: "rgba(70, 161, 255, 0.13)" },
        }],
      });
    }

    draw();
    const resize = new ResizeObserver(() => chart.resize());
    resize.observe(element);
    const theme = new MutationObserver(draw);
    theme.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    return () => {
      resize.disconnect();
      theme.disconnect();
      chart.dispose();
    };
  }, [points, unit]);

  if (!points.some((point) => point.value != null)) {
    return <p className="notice">Aucune valeur de {metric.toLowerCase()} disponible sur cette période.</p>;
  }
  return (
    <div>
      <div className="temperature-chart" ref={host} role="img" aria-label={label} />
      <details className="chart-data">
        <summary>Voir les valeurs de {metric.toLowerCase()}</summary>
        <table>
          <thead><tr><th scope="col">Période</th><th scope="col">{metric}</th></tr></thead>
          <tbody>{points.map((point, index) => (
            <tr key={`${point.label}-${index}`}><th scope="row">{point.label}</th><td>{formatValue(point.value, unit)}</td></tr>
          ))}</tbody>
        </table>
      </details>
    </div>
  );
}

export function TemperatureChart({ points, label, units }: { points: TemperaturePoint[]; label: string; units: Units }) {
  const unit = displayUnit("°C", units);
  return (
    <MetricChart
      points={points.map(({ label: pointLabel, temperature }) => ({
        label: pointLabel, value: displayNumber(temperature, "°C", units),
      }))}
      label={`${label}, en ${unit}`}
      metric="Température"
      unit={unit}
    />
  );
}
