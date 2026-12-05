"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  createChart,
  ColorType,
  IChartApi,
  CandlestickSeries,
  HistogramSeries,
  LineSeries,
  LineStyle,
  CandlestickData,
  Time
} from "lightweight-charts";
import { Candle, ChartOverlays } from "@/lib/api";
import { BarChart2, Maximize2 } from "lucide-react";

interface TradeLevels {
  entryLow: number;
  entryHigh: number;
  stopLoss: number;
  target1: number;
  target2?: number;
}

interface Props {
  candles: Candle[];
  symbol: string;
  overlays?: ChartOverlays | null;
  tradeLevels?: TradeLevels | null;
}

export default function TradingViewChart({ candles, symbol, overlays, tradeLevels }: Props) {
  const chartContainerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const [showEmas, setShowEmas] = useState(true);
  const [showVwap, setShowVwap] = useState(true);
  const [showLevels, setShowLevels] = useState(true);
  const [hoverOhlc, setHoverOhlc] = useState<{ open: number; high: number; low: number; close: number } | null>(null);

  useEffect(() => {
    if (!chartContainerRef.current || candles.length === 0) return;

    if (chartRef.current) {
      chartRef.current.remove();
      chartRef.current = null;
    }

    const chart = createChart(chartContainerRef.current, {
      layout: {
        background: { type: ColorType.Solid, color: "#090d1a" },
        textColor: "#64748b",
        fontSize: 11,
      },
      grid: {
        vertLines: { color: "#131a2c" },
        horzLines: { color: "#131a2c" },
      },
      crosshair: {
        vertLine: { color: "#38bdf8", width: 1, style: 3 },
        horzLine: { color: "#38bdf8", width: 1, style: 3 },
      },
      rightPriceScale: {
        borderColor: "#1e293b",
        scaleMargins: {
          top: 0.1,
          bottom: 0.25,
        },
      },
      timeScale: {
        borderColor: "#1e293b",
        timeVisible: true,
        fixLeftEdge: true,
      },
      width: chartContainerRef.current.clientWidth,
      height: window.innerWidth < 768 ? 280 : 420,
    });

    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: "#10b981",
      downColor: "#f43f5e",
      borderUpColor: "#10b981",
      borderDownColor: "#f43f5e",
      wickUpColor: "#10b981",
      wickDownColor: "#f43f5e",
    });

    const volumeSeries = chart.addSeries(HistogramSeries, {
      color: "#0284c7",
      priceFormat: {
        type: "volume",
      },
      priceScaleId: "",
    });

    volumeSeries.priceScale().applyOptions({
      scaleMargins: {
        top: 0.82,
        bottom: 0,
      },
    });

    // Format & sort data
    const sorted = [...candles].sort(
      (a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime()
    );

    // Format timestamps: for intraday (5m, 1m, 1h, 15m), use Unix timestamp in seconds;
    // for daily / multi-day, YYYY-MM-DD string is supported.
    const isIntraday = sorted.length > 1 && (
      new Date(sorted[sorted.length - 1].timestamp).getTime() - new Date(sorted[0].timestamp).getTime()
    ) < (30 * 24 * 60 * 60 * 1000);

    const formattedCandles: CandlestickData<Time>[] = sorted.map((c) => {
      const d = new Date(c.timestamp);
      const timeVal = isIntraday
        ? (Math.floor(d.getTime() / 1000) as unknown as Time)
        : ((d.toISOString().split("T")[0]) as unknown as Time);
      return {
        time: timeVal,
        open: c.open,
        high: c.high,
        low: c.low,
        close: c.close,
      };
    });

    const formattedVolumes = sorted.map((c) => {
      const d = new Date(c.timestamp);
      const timeVal = isIntraday
        ? (Math.floor(d.getTime() / 1000) as unknown as Time)
        : ((d.toISOString().split("T")[0]) as unknown as Time);
      return {
        time: timeVal,
        value: c.volume,
        color: c.close >= c.open ? "rgba(16, 185, 129, 0.45)" : "rgba(244, 63, 94, 0.45)",
      };
    });

    candleSeries.setData(formattedCandles);
    volumeSeries.setData(formattedVolumes);

    const formatLinePoints = (pts?: Array<{ timestamp: string; value: number }>) =>
      (pts || []).map((p) => {
        const d = new Date(p.timestamp);
        const timeVal = isIntraday
          ? (Math.floor(d.getTime() / 1000) as unknown as Time)
          : ((d.toISOString().split("T")[0]) as unknown as Time);
        return { time: timeVal, value: p.value };
      });

    if (showEmas && overlays) {
      if (overlays.ema_20?.length) {
        const s = chart.addSeries(LineSeries, { color: "#22d3ee", lineWidth: 1, priceLineVisible: false });
        s.setData(formatLinePoints(overlays.ema_20));
      }
      if (overlays.ema_50?.length) {
        const s = chart.addSeries(LineSeries, { color: "#f59e0b", lineWidth: 1, priceLineVisible: false });
        s.setData(formatLinePoints(overlays.ema_50));
      }
      if (overlays.ema_200?.length) {
        const s = chart.addSeries(LineSeries, { color: "#a78bfa", lineWidth: 1, priceLineVisible: false });
        s.setData(formatLinePoints(overlays.ema_200));
      }
    }

    if (showVwap && overlays?.vwap?.length) {
      const s = chart.addSeries(LineSeries, {
        color: "#f472b6",
        lineWidth: 2,
        lineStyle: LineStyle.Dashed,
        priceLineVisible: false,
      });
      s.setData(formatLinePoints(overlays.vwap));
    }

    if (showLevels && tradeLevels) {
      candleSeries.createPriceLine({
        price: tradeLevels.entryHigh,
        color: "#34d399",
        lineWidth: 1,
        lineStyle: LineStyle.Dashed,
        axisLabelVisible: true,
        title: "Entry",
      });
      candleSeries.createPriceLine({
        price: tradeLevels.stopLoss,
        color: "#fb7185",
        lineWidth: 2,
        lineStyle: LineStyle.Solid,
        axisLabelVisible: true,
        title: "SL",
      });
      candleSeries.createPriceLine({
        price: tradeLevels.target1,
        color: "#10b981",
        lineWidth: 2,
        lineStyle: LineStyle.Dotted,
        axisLabelVisible: true,
        title: "T1",
      });
      if (tradeLevels.target2) {
        candleSeries.createPriceLine({
          price: tradeLevels.target2,
          color: "#38bdf8",
          lineWidth: 1,
          lineStyle: LineStyle.Dotted,
          axisLabelVisible: true,
          title: "T2",
        });
      }
    }

    chart.subscribeCrosshairMove((param) => {
      if (!param.time || !param.seriesData) {
        setHoverOhlc(null);
        return;
      }
      const data = param.seriesData.get(candleSeries) as CandlestickData<Time> | undefined;
      if (data && typeof data.open === "number") {
        setHoverOhlc({ open: data.open, high: data.high, low: data.low, close: data.close });
      } else {
        setHoverOhlc(null);
      }
    });

    chart.timeScale().fitContent();
    chartRef.current = chart;

    const handleResize = () => {
      if (chartContainerRef.current && chartRef.current) {
        chartRef.current.applyOptions({
          width: chartContainerRef.current.clientWidth,
        });
      }
    };

    window.addEventListener("resize", handleResize);

    return () => {
      window.removeEventListener("resize", handleResize);
      if (chartRef.current) {
        chartRef.current.remove();
        chartRef.current = null;
      }
    };
  }, [candles, symbol, overlays, tradeLevels, showEmas, showVwap, showLevels]);

  const latestCandle = candles[candles.length - 1];
  const displayOhlc = hoverOhlc || latestCandle;

  return (
    <div className="w-full bg-[#090d1a] border border-slate-800/90 rounded-2xl p-4 shadow-2xl relative overflow-hidden">
      {/* Chart Header Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between pb-3 mb-2 border-b border-slate-800/70 gap-3">
        <div className="flex items-center space-x-3">
          <div className="flex items-baseline space-x-2">
            <span className="font-black text-xl text-slate-100 tracking-tight">{symbol}</span>
            <span className="text-[10px] font-bold bg-slate-800/80 text-emerald-400 border border-slate-700/80 px-2 py-0.5 rounded uppercase">
              NSE EQ
            </span>
          </div>

          {displayOhlc && (
            <div className="hidden sm:flex items-center space-x-3 text-xs font-mono">
              <span className="text-slate-400">O: <strong className="text-slate-200">{displayOhlc.open.toFixed(2)}</strong></span>
              <span className="text-slate-400">H: <strong className="text-emerald-400">{displayOhlc.high.toFixed(2)}</strong></span>
              <span className="text-slate-400">L: <strong className="text-rose-400">{displayOhlc.low.toFixed(2)}</strong></span>
              <span className="text-slate-400">C: <strong className="text-slate-100 font-bold">{displayOhlc.close.toFixed(2)}</strong></span>
            </div>
          )}
        </div>

        {/* Overlay Toggle Pills */}
        <div className="flex items-center space-x-1 bg-slate-900/90 p-1 rounded-lg border border-slate-800 text-[11px] font-bold">
          <button
            onClick={() => setShowEmas((v) => !v)}
            className={`px-2.5 py-1 rounded transition ${
              showEmas
                ? "bg-cyan-500/20 text-cyan-300 border border-cyan-500/40"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            EMA 20/50/200
          </button>
          {overlays?.vwap && overlays.vwap.length > 0 && (
            <button
              onClick={() => setShowVwap((v) => !v)}
              className={`px-2.5 py-1 rounded transition ${
                showVwap
                  ? "bg-pink-500/20 text-pink-300 border border-pink-500/40"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              VWAP
            </button>
          )}
          <button
            onClick={() => setShowLevels((v) => !v)}
            className={`px-2.5 py-1 rounded transition ${
              showLevels
                ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/40"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            Trade Levels
          </button>
        </div>
      </div>

      {/* Color-Coded Legend */}
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[10px] text-slate-400 pb-2">
        {showEmas && overlays && (
          <>
            <span className="flex items-center space-x-1"><span className="h-0.5 w-3 bg-cyan-400 inline-block" /><span>EMA 20</span></span>
            <span className="flex items-center space-x-1"><span className="h-0.5 w-3 bg-amber-400 inline-block" /><span>EMA 50</span></span>
            {overlays.ema_200?.length > 0 && (
              <span className="flex items-center space-x-1"><span className="h-0.5 w-3 bg-violet-400 inline-block" /><span>EMA 200</span></span>
            )}
          </>
        )}
        {showVwap && overlays?.vwap && overlays.vwap.length > 0 && (
          <span className="flex items-center space-x-1"><span className="h-0.5 w-3 bg-pink-400 inline-block" /><span>VWAP</span></span>
        )}
        {showLevels && tradeLevels && (
          <>
            <span className="flex items-center space-x-1"><span className="h-0.5 w-3 bg-emerald-400 inline-block" /><span>Entry / T1</span></span>
            <span className="flex items-center space-x-1"><span className="h-0.5 w-3 bg-rose-400 inline-block" /><span>Stop-Loss</span></span>
          </>
        )}
      </div>

      {/* Chart Canvas */}
      <div ref={chartContainerRef} className="w-full relative rounded-xl overflow-hidden" />

      {/* Footer Indicators */}
      <div className="mt-2 pt-2 border-t border-slate-800/60 flex items-center justify-between text-[11px] text-slate-400">
        <div className="flex items-center space-x-4">
          <span className="flex items-center space-x-1.5">
            <span className="h-2 w-2 rounded-full bg-emerald-500" />
            <span>Bullish Candle</span>
          </span>
          <span className="flex items-center space-x-1.5">
            <span className="h-2 w-2 rounded-full bg-rose-500" />
            <span>Bearish Candle</span>
          </span>
          <span className="flex items-center space-x-1.5 hidden sm:inline-flex">
            <span className="h-2 w-2 rounded-full bg-sky-500" />
            <span>Volume Histogram</span>
          </span>
        </div>
        <span className="font-mono text-slate-400">{candles.length} Daily Sessions</span>
      </div>
    </div>
  );
}
