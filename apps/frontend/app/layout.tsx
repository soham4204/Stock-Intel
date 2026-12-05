import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "StockIntel - Indian Stock Intelligence Platform",
  description: "AI-Powered Quantitative Swing Trading & Paper Trading Platform for NSE/BSE",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark h-full antialiased" suppressHydrationWarning>
      <body className="min-h-full flex flex-col bg-slate-950 text-slate-100 font-sans" suppressHydrationWarning>
        {children}
      </body>
    </html>
  );
}
