"use client";

import { useEffect, useState, useCallback, useRef } from "react";
import { KronosWebSocket } from "@/lib/websocket";
import type { LiveCandle, TrajectoryPoint, MetricsData, LiveStatus } from "@/lib/types";
import { Chart } from "@/components/Chart";
import { MetricsPanel } from "@/components/MetricsPanel";
import { ControlBar } from "@/components/ControlBar";

const API = process.env.NEXT_PUBLIC_API_URL || "";

export default function Home() {
  const [candles, setCandles] = useState<LiveCandle[]>([]);
  const [trajectories, setTrajectories] = useState<TrajectoryPoint[]>([]);
  const [metrics, setMetrics] = useState<MetricsData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [liveStatus, setLiveStatus] = useState<LiveStatus>({
    running: false, candles: 0, predictions: 0, websocket_clients: 0,
  });
  const wsRef = useRef<KronosWebSocket | null>(null);
  const [mode, setMode] = useState<"live" | "replay">("live");

  useEffect(() => {
    const ws = new KronosWebSocket();
    wsRef.current = ws;

    const unsub1 = ws.on("candle_update", (data: LiveCandle) => {
      setCandles((prev) => [...prev, data].slice(-300));
    });
    const unsub2 = ws.on("trajectory_update", (data: { trajectories: TrajectoryPoint[] }) => {
      setTrajectories(data.trajectories);
    });
    const unsub3 = ws.on("metrics_update", (data: MetricsData) => {
      setMetrics(data);
    });

    ws.connect();

    const pollStatus = setInterval(async () => {
      try {
        const res = await fetch(`${API}/api/v1/live/status`);
        if (res.ok) {
          const data: LiveStatus = await res.json();
          setLiveStatus(data);
          setError(null);
        }
      } catch {
        setError("Cannot reach API server");
      }
    }, 2000);

    return () => {
      ws.disconnect();
      clearInterval(pollStatus);
      unsub1(); unsub2(); unsub3();
    };
  }, []);

  const handleStartLive = useCallback(async () => {
    setError(null);
    try {
      const res = await fetch(`${API}/api/v1/live/start`, { method: "POST" });
      if (!res.ok) setError("Failed to start live mode");
    } catch {
      setError("Cannot connect to API server");
    }
  }, []);

  const handleStopLive = useCallback(async () => {
    setError(null);
    try {
      const res = await fetch(`${API}/api/v1/live/stop`, { method: "POST" });
      if (!res.ok) setError("Failed to stop live mode");
    } catch {
      setError("Cannot connect to API server");
    }
  }, []);

  return (
    <div className="flex flex-col h-screen bg-[#0a0a0f] text-[#e2e8f0] overflow-hidden">
      <ControlBar
        status={liveStatus}
        mode={mode}
        onModeChange={setMode}
        onStartLive={handleStartLive}
        onStopLive={handleStopLive}
        error={error}
      />
      <div className="flex flex-1 overflow-hidden" style={{ height: "calc(100vh - 48px)" }}>
        <div
          id="chart-container"
          className="flex-1 relative overflow-hidden"
          style={{ minWidth: 0 }}
        >
          {candles.length === 0 && (
            <div className="absolute inset-0 flex items-center justify-center text-[#475569] font-mono text-sm z-10">
              <div className="text-center">
                <div className="w-4 h-4 border border-[#3b82f6] border-t-transparent rounded-full animate-spin mx-auto mb-3" />
                Connect and start Live mode to see chart
              </div>
            </div>
          )}
          <Chart candles={candles} trajectories={trajectories} mode={mode} />
        </div>
        <MetricsPanel metrics={metrics} status={liveStatus} />
      </div>
    </div>
  );
}
