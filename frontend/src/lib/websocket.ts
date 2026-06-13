const API = process.env.NEXT_PUBLIC_API_URL || "";

function getWsHost(): string {
  if (API) return API.replace(/^http/, "ws");
  if (typeof window !== "undefined") {
    return `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${window.location.host}`;
  }
  return "ws://localhost:8000";
}

export class KronosWebSocket {
  private ws: WebSocket | null = null;
  private handlers: Map<string, Set<(data: any) => void>> = new Map();
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private shouldReconnect = true;
  private url: string;

  constructor(url?: string) {
    this.url = url || `${getWsHost()}/api/v1/ws`;
  }

  connect() {
    if (this.ws?.readyState === WebSocket.OPEN) return;
    if (typeof window === "undefined") return;
    this.shouldReconnect = true;

    try {
      this.ws = new WebSocket(this.url);
    } catch (e) {
      console.warn("[WS] Failed to create WebSocket:", e);
      this.scheduleReconnect();
      return;
    }

    this.ws.onopen = () => console.log("[WS] Connected");

    this.ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        const { event: eventName, data } = msg;
        const handlers = this.handlers.get(eventName);
        if (handlers) handlers.forEach((fn) => fn(data));
      } catch (e) {
        console.warn("[WS] Parse error:", e);
      }
    };

    this.ws.onclose = () => {
      if (this.shouldReconnect) this.scheduleReconnect();
    };

    this.ws.onerror = () => {
      this.ws?.close();
    };
  }

  private scheduleReconnect() {
    if (!this.shouldReconnect || typeof window === "undefined") return;
    this.reconnectTimer = setTimeout(() => this.connect(), 3000);
  }

  disconnect() {
    this.shouldReconnect = false;
    if (this.reconnectTimer) clearTimeout(this.reconnectTimer);
    if (this.ws) {
      this.ws.onclose = null;
      this.ws.close();
      this.ws = null;
    }
  }

  on(event: string, handler: (data: any) => void) {
    if (!this.handlers.has(event)) this.handlers.set(event, new Set());
    this.handlers.get(event)!.add(handler);
    return () => this.handlers.get(event)?.delete(handler);
  }

  get isConnected() {
    return this.ws?.readyState === WebSocket.OPEN;
  }
}
