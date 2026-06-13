export interface LiveCandle {
  timestamp: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  symbol: string;
  timeframe: string;
}

export interface TrajectoryPoint {
  timestamp: string;
  open: number;
  high: number;
  low: number;
  close: number;
}

export interface PredictionData {
  timestamp: string;
  close: number;
  predicted_close: number;
  context_length: number;
  prediction_horizon: number;
  num_trajectories: number;
  trajectories: TrajectoryPoint[];
  inference_time_ms: number;
}

export interface MetricsData {
  directional_accuracy: number;
  mae: number;
  avg_inference_time_ms: number;
  num_predictions: number;
  confidence_calibration: number;
}

export interface LiveStatus {
  running: boolean;
  candles: number;
  predictions: number;
  websocket_clients: number;
}

export type WsEvent =
  | { event: "candle_update"; data: LiveCandle }
  | { event: "prediction_update"; data: any }
  | { event: "trajectory_update"; data: { trajectories: TrajectoryPoint[] } }
  | { event: "metrics_update"; data: MetricsData };
