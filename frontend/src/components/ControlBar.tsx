"use client";

import type { LiveStatus } from "@/lib/types";

interface ControlBarProps {
  status: LiveStatus;
  mode: "live" | "replay";
  onModeChange: (mode: "live" | "replay") => void;
  onStartLive: () => void;
  onStopLive: () => void;
  error?: string | null;
}

export function ControlBar({
  status, mode, onModeChange, onStartLive, onStopLive, error,
}: ControlBarProps) {
  const isRunning = status.running;

  return (
    <div className="h-12 bg-[#12121a] border-b border-[#1e1e2a] flex items-center px-4 gap-4 shrink-0">
      <div className="flex items-center gap-2 mr-4">
        <div className="w-2 h-2 rounded-full bg-[#3b82f6] animate-pulse-glow" />
        <span className="text-sm font-mono font-semibold tracking-tight text-[#e2e8f0]">
          KRONOS
        </span>
      </div>

      <div className="flex items-center gap-1 text-xs font-mono">
        <button
          onClick={() => onModeChange("live")}
          className={`px-3 py-1 rounded transition-colors ${
            mode === "live" ? "bg-[#1e1e2a] text-[#e2e8f0]" : "text-[#475569] hover:text-[#94a3b8]"
          }`}
        >
          Live
        </button>
        <button
          onClick={() => onModeChange("replay")}
          className={`px-3 py-1 rounded transition-colors ${
            mode === "replay" ? "bg-[#1e1e2a] text-[#e2e8f0]" : "text-[#475569] hover:text-[#94a3b8]"
          }`}
        >
          Replay
        </button>
      </div>

      <div className="flex-1 min-w-0">
        {error && (
          <span className="text-[#ef4444] text-[10px] font-mono">{error}</span>
        )}
      </div>

      <button
        onClick={isRunning ? onStopLive : onStartLive}
        className={`px-3 py-1 text-xs font-mono rounded border transition-colors ${
          isRunning
            ? "border-[#ef4444] text-[#ef4444] hover:bg-[#ef4444]/10"
            : "border-[#22c55e] text-[#22c55e] hover:bg-[#22c55e]/10"
        }`}
      >
        {isRunning ? "Stop Live" : "Start Live"}
      </button>

      <div className="flex items-center gap-2 text-[10px] font-mono text-[#475569]">
        {isRunning && (
          <>
            <span className="w-1.5 h-1.5 rounded-full bg-[#22c55e] animate-pulse" />
            <span>REC</span>
          </>
        )}
        <span>{status.candles}c | {status.predictions}p</span>
      </div>
    </div>
  );
}
