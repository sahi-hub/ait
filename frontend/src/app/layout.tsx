import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Kronos — XAUUSD Forecasting",
  description: "AI-powered market forecasting laboratory",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
