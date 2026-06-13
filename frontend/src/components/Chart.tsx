"use client";

import { useEffect, useRef } from "react";
import { createChart, IChartApi, ISeriesApi, ColorType, CrosshairMode } from "lightweight-charts";
import type { LiveCandle, TrajectoryPoint } from "@/lib/types";

interface ChartProps {
  candles: LiveCandle[];
  trajectories: TrajectoryPoint[];
  mode: "live" | "replay";
}

export function Chart({ candles, trajectories, mode }: ChartProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const candleSeriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const predAreaRef = useRef<ISeriesApi<"Area"> | null>(null);
  const predLineRef = useRef<ISeriesApi<"Line"> | null>(null);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const chart = createChart(container, {
      layout: {
        background: { type: ColorType.Solid, color: "#0a0a0f" },
        textColor: "#475569",
        fontSize: 11,
        fontFamily: "JetBrains Mono, monospace",
      },
      width: container.clientWidth || 600,
      height: container.clientHeight || 400,
      grid: {
        vertLines: { color: "#1e1e2a" },
        horzLines: { color: "#1e1e2a" },
      },
      crosshair: { mode: CrosshairMode.Normal },
      rightPriceScale: {
        borderColor: "#1e1e2a",
        scaleMargins: { top: 0.05, bottom: 0.1 },
      },
      timeScale: {
        borderColor: "#1e1e2a",
        timeVisible: true,
        secondsVisible: false,
      },
    });

    const candleSeries = chart.addCandlestickSeries({
      upColor: "#22c55e",
      downColor: "#ef4444",
      borderUpColor: "#22c55e",
      borderDownColor: "#ef4444",
      wickUpColor: "#22c55e",
      wickDownColor: "#ef4444",
      priceFormat: { type: "price", precision: 2, minMove: 0.01 },
    });

    const predArea = chart.addAreaSeries({
      lineColor: "#3b82f6",
      topColor: "rgba(59, 130, 246, 0.15)",
      bottomColor: "rgba(59, 130, 246, 0.01)",
      lineWidth: 1,
      priceFormat: { type: "price", precision: 2, minMove: 0.01 },
    });

    const predLine = chart.addLineSeries({
      color: "#3b82f6",
      lineWidth: 2,
      priceFormat: { type: "price", precision: 2, minMove: 0.01 },
    });

    chartRef.current = chart;
    candleSeriesRef.current = candleSeries;
    predAreaRef.current = predArea;
    predLineRef.current = predLine;

    const observer = new ResizeObserver((entries) => {
      for (const entry of entries) {
        const { width, height } = entry.contentRect;
        if (width > 0 && height > 0) {
          chart.applyOptions({ width, height });
        }
      }
    });
    observer.observe(container);

    return () => {
      observer.disconnect();
      chart.remove();
    };
  }, []);

  useEffect(() => {
    const series = candleSeriesRef.current;
    if (!series || candles.length === 0) return;
    series.setData(
      candles.map((c) => ({
        time: Math.floor(new Date(c.timestamp).getTime() / 1000) as any,
        open: c.open,
        high: c.high,
        low: c.low,
        close: c.close,
      }))
    );
    chartRef.current?.timeScale().fitContent();
  }, [candles]);

  useEffect(() => {
    const line = predLineRef.current;
    const area = predAreaRef.current;
    if (!line || !area || trajectories.length === 0) {
      line?.setData([]);
      area?.setData([]);
      return;
    }
    const lastCandleTime =
      candles.length > 0
        ? Math.floor(new Date(candles[candles.length - 1].timestamp).getTime() / 1000)
        : Math.floor(Date.now() / 1000);

    const data = trajectories.map((t) => ({
      time: Math.floor(new Date(t.timestamp).getTime() / 1000) as any,
      value: t.close,
    }));

    line.setData(data);
    area.setData([
      { time: lastCandleTime as any, value: candles[candles.length - 1]?.close ?? data[0]?.value },
      ...data,
    ]);
  }, [trajectories, candles]);

  return (
    <div
      ref={containerRef}
      className="absolute inset-0"
    />
  );
}
