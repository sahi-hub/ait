"use client";

import type { MetricsData, LiveStatus } from "@/lib/types";

interface MetricsPanelProps {
  metrics: MetricsData | null;
  status: LiveStatus;
}

function MetricBlock({ label, value, unit = "", color = "#94a3b8" }: {
  label: string;
  value: string | number;
  unit?: string;
  color?: string;
}) {
  return (
    <div className="animate-fade-in">
      <div className="text-[10px] font-mono uppercase tracking-wider text-[#475569] mb-1">
        {label}
      </div>
      <div className="text-sm font-mono" style={{ color }}>
        {typeof value === "number" ? value.toLocaleString() : value}
        {unit && <span className="text-[#475569] text-[10px] ml-1">{unit}</span>}
      </div>
    </div>
  );
}

function Divider() {
  return <div className="h-px bg-[#1e1e2a] my-3" />;
}

export function MetricsPanel({ metrics, status }: MetricsPanelProps) {
  return (
    <div className="w-64 bg-[#12121a] border-l border-[#1e1e2a] flex flex-col overflow-y-auto">
      <div className="px-4 py-3 border-b border-[#1e1e2a]">
        <h2 className="text-[10px] font-mono uppercase tracking-widest text-[#475569]">
          Dashboard
        </h2>
      </div>

      <div className="px-4 py-3 space-y-3 flex-1">
        <MetricBlock
          label="Status"
          value={status.running ? "LIVE" : "IDLE"}
          color={status.running ? "#22c55e" : "#475569"}
        />
        <MetricBlock label="Candles" value={status.candles} />
        <MetricBlock label="Predictions" value={status.predictions} />
        <MetricBlock label="WS Clients" value={status.websocket_clients} />

        <Divider />

        <div className="text-[10px] font-mono uppercase tracking-wider text-[#475569] mb-2">
          Forecasting Metrics
        </div>

        {metrics ? (
          <>
            <MetricBlock
              label="Directional Accuracy"
              value={`${metrics.directional_accuracy.toFixed(1)}`}
              unit="%"
              color={
                metrics.directional_accuracy > 60
                  ? "#22c55e"
                  : metrics.directional_accuracy > 40
                  ? "#f59e0b"
                  : "#ef4444"
              }
            />
            <MetricBlock
              label="Mean Absolute Error"
              value={metrics.mae.toFixed(4)}
            />
            <MetricBlock
              label="Avg Inference"
              value={metrics.avg_inference_time_ms.toFixed(0)}
              unit="ms"
            />
            <MetricBlock
              label="Predictions Analyzed"
              value={metrics.num_predictions}
            />
            <MetricBlock
              label="Confidence Calibration"
              value={`${(metrics.confidence_calibration * 100).toFixed(1)}`}
              unit="%"
            />
          </>
        ) : (
          <div className="text-xs text-[#475569] font-mono">
            Waiting for predictions...
          </div>
        )}

        <Divider />

        <div className="text-[10px] font-mono uppercase tracking-wider text-[#475569] mb-2">
          System
        </div>
        <MetricBlock label="Model" value="Kronos-base" />
        <MetricBlock label="Context" value="512" unit="candles" />
        <MetricBlock label="Horizon" value="12" unit="candles" />
        <MetricBlock label="Trajectories" value="25" />
      </div>

      <div className="px-4 py-2 border-t border-[#1e1e2a] text-[9px] font-mono text-[#475569]">
        Kronos v0.2.0
      </div>
    </div>
  );
}
