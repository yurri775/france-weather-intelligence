"use client";

import { LineChart } from "echarts/charts";
import { GridComponent, TooltipComponent } from "echarts/components";
import { init, use as registerCharts } from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { useEffect, useRef } from "react";
import { formatValue } from "../lib/display";

registerCharts([LineChart, GridComponent, TooltipComponent, CanvasRenderer]);

export interface TemperaturePoint {
  label: string;
  temperature: number | null;
}

export function TemperatureChart({ points, label }: { points: TemperaturePoint[]; label: string }) {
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
          valueFormatter: (value: string | number) => typeof value === "number" ? formatValue(value, "°C") : "—" },
        xAxis: {
          type: "category", boundaryGap: false, data: points.map((point) => point.label),
          axisTick: { show: false }, axisLabel: { color: muted, hideOverlap: true, fontSize: 13 },
          axisLine: { lineStyle: { color: border } },
        },
        yAxis: {
          type: "value", scale: true, splitNumber: 4,
          axisLabel: { color: muted, formatter: "{value}°", fontSize: 13 },
          splitLine: { lineStyle: { color: border, type: "dashed" } },
        },
        series: [{
          type: "line", data: points.map((point) => point.temperature),
          lineStyle: { color: accent, width: 3 },
          itemStyle: { color: accent }, symbolSize: 7, showSymbol: points.length <= 8,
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
  }, [points]);

  if (!points.some((point) => point.temperature != null)) {
    return <p className="notice">Aucune température disponible sur cette période.</p>;
  }
  return (
    <div>
      <div className="temperature-chart" ref={host} role="img" aria-label={label} />
      <details className="chart-data">
        <summary>Voir les valeurs du graphique</summary>
        <table>
          <thead><tr><th scope="col">Période</th><th scope="col">Température</th></tr></thead>
          <tbody>{points.map((point, index) => (
            <tr key={`${point.label}-${index}`}><th scope="row">{point.label}</th><td>{formatValue(point.temperature, "°C")}</td></tr>
          ))}</tbody>
        </table>
      </details>
    </div>
  );
}
