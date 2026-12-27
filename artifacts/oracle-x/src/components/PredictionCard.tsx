import React, { useRef, useState } from "react";
import { PredictResponse } from "@workspace/api-client-react";
import { GlassCard } from "./ui/GlassCard";
import { ProbBar } from "./ProbBar";
import { StackedProbBar } from "./StackedProbBar";
import {
  AlertTriangle, ShieldCheck, Flame, Zap, Trophy,
  TrendingUp, Target, Plus, Check, Crosshair, Download, Loader2, Swords, Sparkles,
  Copy, ClipboardCheck,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { motion } from "framer-motion";
import { usePickCard } from "@/context/PickCardContext";
import { toPng } from "html-to-image";

interface PredictionCardProps {
  data: PredictResponse;
  homeName: string;
  awayName: string;
  league: string;
}

const ratingConfig = {
  LOCK:  { color: "text-cyan-300", bg: "bg-cyan-400/10", border: "border-cyan-400/25", glow: "", icon: ShieldCheck, label: "Strong signal", sub: "The model sees a clearer lean" },
  GOOD:  { color: "text-amber-400", bg: "bg-amber-400/10", border: "border-amber-400/25", glow: "", icon: Trophy, label: "Good signal", sub: "Useful evidence, with uncertainty" },
  RISKY: { color: "text-orange-300", bg: "bg-orange-300/10", border: "border-orange-300/25", glow: "", icon: Zap, label: "Caution", sub: "Signals are mixed or limited" },
  TRAP:  { color: "text-red-300", bg: "bg-red-300/10", border: "border-red-300/25", glow: "", icon: AlertTriangle, label: "High uncertainty", sub: "The model does not have a clear edge" },
};

function FormDots({ form, side }: { form?: string[]; side: "home" | "away" }) {
  if (!form || form.length === 0) return null;
  return (
    <div className={cn("flex items-center gap-1 mt-2", side === "away" ? "justify-end" : "justify-center")}>
      {form.map((r, i) => (
        <span
          key={i}
          className={cn(
            "w-5 h-5 rounded-full flex items-center justify-center text-[9px] font-black border",
            r === "W"
              ? "bg-emerald-400/20 text-emerald-400 border-emerald-400/30"
              : r === "D"
              ? "bg-slate-500/20 text-slate-400 border-slate-500/30"
              : "bg-rose-400/20 text-rose-400 border-rose-400/30"
          )}
        >
          {r}
        </span>
      ))}
    </div>
  );
}

function ScoreTile({
  h, a, prob, maxProb, homeName, awayName, index,
}: { h: number; a: number; prob: number; maxProb: number; homeName: string; awayName: string; index: number }) {
  const isHome = h > a;
  const isDraw = h === a;
  const isGG   = h > 0 && a > 0;
  const relPct = prob / maxProb;
  const pct    = (prob * 100).toFixed(1);

  const resultColor = isHome ? "text-primary" : isDraw ? "text-slate-400" : "text-amber-400";
  const resultLabel = isHome ? "H" : isDraw ? "D" : "A";

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.9 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ duration: 0.3, delay: index * 0.04 }}
      className={cn(
        "relative flex flex-col items-center gap-1.5 p-3 rounded-xl border transition-all duration-200",
        index === 0
          ? "bg-primary/10 border-primary/30 shadow-[0_0_16px_rgba(6,182,212,0.15)]"
          : relPct > 0.6
            ? "bg-white/6 border-white/12"
            : "bg-white/3 border-white/6"
      )}
    >
      {index === 0 && (
        <div className="absolute -top-2 left-1/2 -translate-x-1/2 text-[9px] bg-primary text-primary-foreground px-1.5 py-0.5 rounded-full font-bold uppercase tracking-wide whitespace-nowrap">
          Most likely
        </div>
      )}
      <div className="flex items-center gap-1.5 mt-1">
        <span className={cn("text-xl font-black font-display", index === 0 ? "text-primary" : "text-white")}>{h}</span>
        <span className="text-slate-600 text-sm font-bold">–</span>
        <span className={cn("text-xl font-black font-display", index === 0 ? "text-primary" : "text-white")}>{a}</span>
      </div>
      <span className={cn("text-xs font-bold", index === 0 ? "text-primary" : relPct > 0.6 ? "text-white/70" : "text-slate-500")}>
        {pct}%
      </span>
      <div className="w-full h-1 bg-white/6 rounded-full overflow-hidden">
        <div
          className={cn("h-full rounded-full", index === 0 ? "bg-primary" : "bg-white/25")}
          style={{ width: `${relPct * 100}%` }}
        />
      </div>
      <div className="flex items-center gap-1 flex-wrap justify-center">
        <span className={cn("text-[9px] font-bold uppercase tracking-wide px-1.5 py-0.5 rounded-md", resultColor,
          isHome ? "bg-primary/12" : isDraw ? "bg-slate-700/50" : "bg-amber-500/12"
        )}>
          {resultLabel}
        </span>
        {isGG && (
          <span className="text-[9px] font-bold uppercase tracking-wide text-emerald-400 bg-emerald-400/10 px-1.5 py-0.5 rounded-md">GG</span>
        )}
      </div>
    </motion.div>
  );
}

export function PredictionCard({ data, homeName, awayName, league }: PredictionCardProps) {
  const { addPick, removePick, hasPick, openCard } = usePickCard();
  const pickId = `${league}-${homeName}-${awayName}`;
  const inSlip = hasPick(pickId);
  const cardRef = useRef<HTMLDivElement>(null);
  const [sharing, setSharing] = useState(false);
  const [copied, setCopied] = useState(false);


  const handleCard = () => {
    if (inSlip) {
      removePick(pickId);
    } else {
      addPick({
        id: pickId, home: homeName, away: awayName, league,
        dc: data.dc, dcProb: data.dcProb, rating: data.rating,
        hXg: data.hXg, aXg: data.aXg,
        ov15: data.ov15, ov15Prob: data.ov15Prob,
        gg: data.gg,
        warnings: data.warnings || [],
        hw: data.hw, dr: data.dr, aw: data.aw,
      });
      openCard();
    }
  };

  const handleShare = async () => {
    if (!cardRef.current || sharing) return;
    setSharing(true);
    try {
      const dataUrl = await toPng(cardRef.current, {
        backgroundColor: "#0d1421",
        pixelRatio: 2,
        style: { borderRadius: "16px", padding: "8px" },
      });
      const link = document.createElement("a");
      link.download = `musa-predict_${homeName.replace(/\s/g, "-")}_vs_${awayName.replace(/\s/g, "-")}.png`;
      link.href = dataUrl;
      link.click();
    } catch (e) {
      console.error("Share failed", e);
    } finally {
      setSharing(false);
    }
  };

  const handleCopy = async () => {
    const lines = [
      `⚽ MUSA PREDICT`,
      `${homeName} vs ${awayName}`,
      `─────────────────────────`,
      `🎯 Rating: ${data.rating}`,
      `📊 Home ${(data.hw * 100).toFixed(0)}% | Draw ${(data.dr * 100).toFixed(0)}% | Away ${(data.aw * 100).toFixed(0)}%`,
      `⚡ Double Chance: ${data.dc} — ${(data.dcProb * 100).toFixed(0)}%`,
      `📈 xG: ${data.hXg.toFixed(2)} vs ${data.aXg.toFixed(2)}`,
      `🔴 Over 1.5: ${data.ov15} (${(data.ov15Prob * 100).toFixed(0)}%) | BTTS: ${data.gg} (${(data.ggProb * 100).toFixed(0)}%)`,
      `─────────────────────────`,
      `Predicted by Musa Predict`,
    ].filter(Boolean).join("\n");
    try {
      await navigator.clipboard.writeText(lines);
      setCopied(true);
      setTimeout(() => setCopied(false), 2500);
    } catch {
      // clipboard blocked — silently ignore
    }
  };

  const config = ratingConfig[data.rating as keyof typeof ratingConfig] ?? ratingConfig.RISKY;
  const RatingIcon = config.icon;

  const topScores = data.topScores || [];
  const maxProb   = topScores[0]?.prob || 1;
  const top       = topScores[0];
  const topImpliedOdds = top ? (1 / top.prob) : 0;

  const second        = topScores[1];
  const scoreCluster = top
    ? topScores
        .slice(0, 6)
        .filter((score) =>
          (score.h === top.h && Math.abs(score.a - top.a) <= 1) ||
          (score.a === top.a && Math.abs(score.h - top.h) <= 1) ||
          (score.h - score.a === top.h - top.a && Math.abs(score.h - top.h) <= 1)
        )
        .slice(0, 3)
    : [];
  const scoreClusterLabel = scoreCluster.length >= 2
    ? scoreCluster.map((score) => `${score.h}–${score.a}`).join(" · ")
    : null;
  const confidence    = data.confidenceLabel ?? "MODERATE";
  const confidenceScore = data.confidence ?? 50;
  const confidenceTone = confidence === "HIGH"     ? "text-emerald-400 bg-emerald-400/12 border-emerald-400/30"
    : confidence === "GOOD"     ? "text-primary bg-primary/12 border-primary/30"
    : confidence === "MODERATE" ? "text-amber-400 bg-amber-400/10 border-amber-400/25"
    : "text-rose-400 bg-rose-400/10 border-rose-400/25";

  return (
    <div ref={cardRef} className="w-full max-w-4xl mx-auto space-y-4">

      {/* ── Rating hero banner (prominent) ── */}
      <motion.div
        initial={{ opacity: 0, y: -8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4 }}
        className={cn(
          "relative overflow-hidden rounded-2xl border px-3 py-3 sm:px-4 sm:py-3.5",
          config.bg, config.border, config.glow
        )}
      >
        {/* Sweep shimmer */}
        <div className="absolute inset-0 bg-gradient-to-r from-transparent via-white/5 to-transparent -translate-x-full animate-[shimmer_3s_ease-in-out_infinite]" />

        <div className="flex items-center justify-between gap-3 relative z-10">
          {/* Left: icon + label + sub */}
          <div className="flex items-center gap-3 min-w-0">
            <div className={cn("p-2 rounded-lg border shrink-0", config.bg, config.border)}>
              <RatingIcon className={cn("w-5 h-5", config.color)} />
            </div>
            <div className="min-w-0">
              <p className="text-[9px] text-slate-500 uppercase tracking-widest font-semibold mb-0.5">
                Evidence Strength
              </p>
              <p className={cn("text-xl sm:text-2xl font-display font-black leading-none truncate", config.color)}>
                {data.rating}
              </p>
              <p className="text-slate-500 text-[10px] sm:text-xs mt-0.5 font-medium truncate">{config.sub}</p>
            </div>
          </div>

          {/* Right: badges + action buttons */}
          <div className="flex flex-col items-end gap-1.5 shrink-0">
            {/* Tags */}
            <div className="flex items-center gap-1.5 flex-wrap justify-end">
              {data.isDerby && (
                <div className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-rose-500/12 border border-rose-500/30 text-rose-400 text-[10px] font-bold">
                  <Flame className="w-2.5 h-2.5" /> Derby
                </div>
              )}
              {data.isSimulation && (
                <div className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-violet-500/12 border border-violet-500/30 text-violet-400 text-[10px] font-bold">
                  <Crosshair className="w-2.5 h-2.5" /> Sim
                </div>
              )}
            </div>
            {/* Buttons */}
            <div className="flex items-center gap-1.5">
                <motion.button
                onClick={handleCopy}
                whileTap={{ scale: 0.95 }}
                className={cn(
                  "flex items-center gap-1 px-2 py-1.5 rounded-lg font-semibold text-[10px] sm:text-xs border transition-all duration-200",
                  copied
                    ? "bg-emerald-400/15 text-emerald-400 border-emerald-400/30"
                    : "bg-white/5 text-slate-400 border-white/10 hover:bg-white/8 hover:text-white hover:border-white/20"
                )}
                title="Copy summary"
              >
                {copied ? <><ClipboardCheck className="w-3.5 h-3.5" /> Copied!</> : <><Copy className="w-3.5 h-3.5" /> Copy</>}
              </motion.button>
              <motion.button
                onClick={handleShare}
                whileTap={{ scale: 0.95 }}
                disabled={sharing}
                className="flex items-center gap-1 px-2 py-1.5 rounded-lg font-semibold text-[10px] sm:text-xs border transition-all duration-200 bg-white/5 text-slate-400 border-white/10 hover:bg-white/8 hover:text-white hover:border-white/20 disabled:opacity-50"
                title="Save as image"
              >
                {sharing ? <><Loader2 className="w-3.5 h-3.5 animate-spin" /> Saving…</> : <><Download className="w-3.5 h-3.5" /> Save</>}
              </motion.button>
              <motion.button
                onClick={handleCard}
                whileTap={{ scale: 0.95 }}
                className={cn(
                  "flex items-center gap-1 px-2 py-1.5 rounded-lg font-semibold text-[10px] sm:text-xs border transition-all duration-200",
                  inSlip
                    ? "bg-primary/20 text-primary border-primary/40 shadow-[0_0_12px_rgba(6,182,212,0.25)]"
                    : "bg-white/5 text-white border-white/10 hover:bg-white/8 hover:border-white/20"
                )}
              >
                {inSlip ? <><Check className="w-3.5 h-3.5" /> In Card</> : <><Plus className="w-3.5 h-3.5" /> Card</>}
              </motion.button>
            </div>
          </div>
        </div>
      </motion.div>

      <div className="rounded-xl border border-white/8 bg-white/[0.03] px-3 py-2.5 text-[10px] sm:text-xs text-slate-400 flex flex-wrap items-center gap-x-4 gap-y-1">
        <span>Model: <strong className="text-slate-300">{data.modelVersion || "Oracle X"}</strong></span>
        <span>Sample: <strong className="text-slate-300">{data.sampleDepth?.homeMatches ?? "—"}/{data.sampleDepth?.awayMatches ?? "—"} matches</strong></span>
        <span>Calibration: <strong className="text-amber-300">{data.calibrationStatus === "FOUNDATION_PENDING_OUT_OF_SAMPLE_REPORT" ? "Baseline pending" : "Reported"}</strong></span>
        <span className="text-slate-500">Probabilities are estimates, not guarantees.</span>
      </div>

      {/* Smart recommended market hero */}
      <motion.div initial={{ opacity: 0, scale: 0.97 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.4 }}>
        <GlassCard className="p-6 sm:p-7 border border-primary/30 bg-gradient-to-br from-primary/8 via-primary/4 to-transparent shadow-[0_0_50px_-12px_rgba(6,182,212,0.3)]">
          <div className="flex items-center gap-2 mb-5">
            <Target className="w-3.5 h-3.5 text-primary" />
            <p className="text-[10px] text-primary uppercase tracking-[0.18em] font-bold">
              Model Lean · {data.dc.includes("/") ? "Double Chance" : data.dc.endsWith("Win") ? "Straight Win" : "Draw"}
            </p>
          </div>
          <div className="flex flex-col sm:flex-row items-center justify-between gap-6">
            <div className="text-center sm:text-left">
              <motion.p
                className="text-7xl font-display font-black text-primary leading-none drop-shadow-[0_0_18px_rgba(6,182,212,0.45)]"
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.5, delay: 0.2 }}
              >
                {(data.dcProb * 100).toFixed(0)}<span className="text-4xl font-bold text-primary/50">%</span>
              </motion.p>
              <p className="text-slate-500 text-xs mt-2 font-medium uppercase tracking-widest">Probability</p>
            </div>
            <div className="hidden sm:block w-px h-16 bg-white/8" />
            <div className="flex-1 text-center sm:text-right">
              <p className="text-[10px] text-slate-600 uppercase tracking-widest font-medium mb-2">Strongest model lean</p>
              <p className="text-2xl sm:text-3xl font-bold text-white leading-tight">{data.dc}</p>
              <p className="text-slate-500 text-sm mt-2">
                {data.tiebreaker > 0.03 ? `${homeName} stronger side`
                  : data.tiebreaker < -0.03 ? `${awayName} stronger side`
                  : "Closely matched — draw covered"}
              </p>
            </div>
          </div>
          <div className="mt-5">
            <div className="h-2 w-full bg-slate-800/60 rounded-full overflow-hidden border border-white/4">
              <motion.div
                initial={{ width: 0 }}
                animate={{ width: `${Math.min(100, data.dcProb * 100)}%` }}
                transition={{ duration: 1.2, delay: 0.3, ease: "easeOut" }}
                className="h-full bg-gradient-to-r from-primary to-cyan-300 rounded-full"
              />
            </div>
          </div>
        </GlassCard>
      </motion.div>

      {/* Correct Score hero */}
      {top && (
        <motion.div initial={{ opacity: 0, scale: 0.97 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.4, delay: 0.1 }}>
          <GlassCard className="p-6 sm:p-7 border border-amber-400/25 bg-gradient-to-br from-amber-400/6 via-amber-400/3 to-transparent shadow-[0_0_50px_-12px_rgba(251,191,36,0.25)]">
            <div className="flex items-center gap-2 mb-5">
              <Crosshair className="w-3.5 h-3.5 text-amber-400" />
              <p className="text-[10px] text-amber-400 uppercase tracking-[0.18em] font-bold">Musa's Call · Correct Score</p>
              <span className={cn("ml-auto text-[10px] font-bold uppercase tracking-wide px-2 py-0.5 rounded-md border", confidenceTone)}>
                {confidence} · {confidenceScore}/100
              </span>
            </div>

            <div className="flex flex-col sm:flex-row items-center justify-between gap-6">
              <div className="text-center">
                <p className="text-[10px] text-slate-600 uppercase tracking-widest font-medium mb-2">Most likely score</p>
                <motion.div
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.5, delay: 0.15 }}
                  className="flex items-baseline gap-3 justify-center"
                >
                  <span className="text-7xl sm:text-8xl font-black font-display text-primary leading-none drop-shadow-[0_0_18px_rgba(6,182,212,0.45)]">{top.h}</span>
                  <span className="text-4xl text-slate-700 font-bold">–</span>
                  <span className="text-7xl sm:text-8xl font-black font-display text-white leading-none">{top.a}</span>
                </motion.div>
                <p className="mt-3 text-xs text-slate-500 font-medium">
                  <span className="text-primary/80 font-bold">{homeName}</span>
                  <span className="mx-1.5 text-slate-700">vs</span>
                  <span className="text-white font-bold">{awayName}</span>
                </p>
              </div>

              <div className="hidden sm:block w-px h-24 bg-white/8" />

              <div className="flex flex-row sm:flex-col items-center sm:items-stretch gap-6 sm:gap-3 sm:flex-1 sm:max-w-[180px]">
                <div className="text-center sm:text-right">
                  <p className="text-[9px] text-slate-600 uppercase tracking-widest font-medium mb-0.5">Probability</p>
                  <p className="text-3xl font-display font-black text-primary leading-none">
                    {(top.prob * 100).toFixed(1)}<span className="text-base font-bold text-primary/50">%</span>
                  </p>
                </div>
                <div className="text-center sm:text-right">
                  <p className="text-[9px] text-slate-600 uppercase tracking-widest font-medium mb-0.5">Implied Odds</p>
                  <p className="text-2xl font-display font-black text-amber-400 leading-none">
                    {topImpliedOdds.toFixed(2)}
                  </p>
                </div>
                <div className="text-center sm:text-right">
                  <p className="text-[9px] text-slate-600 uppercase tracking-widest font-medium mb-0.5">Edge vs #2</p>
                  <p className="text-xl font-display font-black text-white leading-none">
                    {second ? `+${((top.prob - second.prob) * 100).toFixed(1)}%` : "—"}
                  </p>
                </div>
              </div>
            </div>

            <div className="mt-6">
              <div className="h-2 w-full bg-slate-800/60 rounded-full overflow-hidden border border-white/4">
                <motion.div
                  initial={{ width: 0 }}
                  animate={{ width: `${confidenceScore}%` }}
                  transition={{ duration: 1.2, delay: 0.25, ease: "easeOut" }}
                  className={cn(
                    "h-full rounded-full",
                    confidence === "HIGH"     ? "bg-gradient-to-r from-emerald-500 via-emerald-400 to-emerald-300"
                    : confidence === "GOOD"   ? "bg-gradient-to-r from-primary via-cyan-300 to-cyan-200"
                    : confidence === "MODERATE" ? "bg-gradient-to-r from-amber-600 via-amber-400 to-amber-300"
                    : "bg-gradient-to-r from-rose-700 via-rose-500 to-rose-400"
                  )}
                />
              </div>
              <div className="flex justify-between mt-1.5 text-[9px] text-slate-700 uppercase tracking-widest font-medium">
                <span>Signal agreement</span>
                <span>{confidence === "HIGH" ? "All signals aligned" : confidence === "GOOD" ? "Strong signal" : confidence === "MODERATE" ? "Moderate signal" : "Use caution"}</span>
              </div>
            </div>

            {topScores.length > 1 && (
              <div className="mt-6 pt-5 border-t border-white/8">
                <div className="flex items-center justify-between mb-3">
                  <p className="text-[10px] text-slate-600 uppercase tracking-widest font-semibold">Likely score cluster</p>
                  <p className="text-[9px] text-slate-700 uppercase tracking-widest font-medium">Top 6 outcomes</p>
                </div>
                {scoreClusterLabel && (
                  <p className="text-xs text-primary/80 mb-3">
                    Related outcomes: <span className="font-bold">{scoreClusterLabel}</span>
                  </p>
                )}
                <div className="grid grid-cols-5 gap-2">
                  {topScores.slice(1, 6).map((s, i) => (
                    <motion.div
                      key={`${s.h}-${s.a}`}
                      initial={{ opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ duration: 0.25, delay: i * 0.04 }}
                      className="flex flex-col items-center gap-1 p-2.5 rounded-lg bg-white/4 border border-white/8 hover:border-white/15 transition-colors"
                    >
                      <div className="flex items-baseline gap-1">
                        <span className="text-base font-bold font-display text-white">{s.h}</span>
                        <span className="text-slate-700 text-xs">–</span>
                        <span className="text-base font-bold font-display text-white">{s.a}</span>
                      </div>
                      <span className="text-[10px] text-slate-500 font-bold">{(s.prob * 100).toFixed(1)}%</span>
                      <span className="text-[9px] text-slate-700 font-medium">@{(1 / s.prob).toFixed(1)}</span>
                    </motion.div>
                  ))}
                </div>
              </div>
            )}
          </GlassCard>
        </motion.div>
      )}

      {/* Narrative + Win probabilities */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <GlassCard className="md:col-span-2 p-6 flex flex-col gap-6">
          <div>
            <p className="text-[10px] text-slate-600 uppercase tracking-widest font-medium mb-2">Match Analysis</p>
            <p className="text-base leading-relaxed text-white font-medium">{data.story}</p>
          </div>
          <div className="pt-5 border-t border-white/6">
            <div className="flex justify-between items-center text-center gap-4">

              {/* Home team */}
              <div className="flex-1">
                <p className="text-[10px] text-slate-600 uppercase tracking-widest mb-1">Home</p>
                <p className="text-sm font-bold text-white truncate">{homeName}</p>
                <FormDots form={data.homeForm} side="home" />
                <p className="mt-2 text-3xl font-black text-primary font-display">{data.hXg.toFixed(2)}</p>
                <p className="text-[10px] text-primary/50 font-medium mt-0.5 uppercase tracking-widest">xG</p>
                {data.eloHome != null && (
                  <p className="text-[10px] text-slate-600 mt-1 font-medium">Elo {data.eloHome}</p>
                )}
              </div>

              <div className="text-slate-700 font-bold shrink-0">vs</div>

              {/* Away team */}
              <div className="flex-1">
                <p className="text-[10px] text-slate-600 uppercase tracking-widest mb-1">Away</p>
                <p className="text-sm font-bold text-white truncate">{awayName}</p>
                <FormDots form={data.awayForm} side="away" />
                <p className="mt-2 text-3xl font-black text-amber-400 font-display">{data.aXg.toFixed(2)}</p>
                <p className="text-[10px] text-amber-400/50 font-medium mt-0.5 uppercase tracking-widest">xG</p>
                {data.eloAway != null && (
                  <p className="text-[10px] text-slate-600 mt-1 font-medium">Elo {data.eloAway}</p>
                )}
              </div>

            </div>
            <StackedProbBar hw={data.hw} dr={data.dr} aw={data.aw} homeName={homeName} awayName={awayName} />
          </div>
        </GlassCard>

        {/* Markets panel */}
        <GlassCard className="p-5 flex flex-col gap-4">
          <div className="flex items-center gap-2">
            <TrendingUp className="w-3.5 h-3.5 text-slate-500" />
            <p className="text-[10px] text-slate-500 uppercase tracking-widest font-medium">Markets</p>
          </div>

          <div>
            <div className="flex items-center justify-between mb-1.5">
              <div>
                <p className="text-xs text-slate-400 font-semibold">Both Teams Score</p>
                <p className="text-[10px] text-slate-600 mt-0.5">GG · independent λ model</p>
              </div>
              <div className="text-right">
                <span className={cn(
                  "text-[10px] font-bold px-2 py-0.5 rounded-md uppercase tracking-wide block mb-1",
                  data.gg === "YES" ? "bg-emerald-400/12 text-emerald-400" : "bg-rose-400/12 text-rose-400"
                )}>{data.gg}</span>
                <span className="text-white font-bold text-sm block">{(data.ggProb * 100).toFixed(1)}%</span>
              </div>
            </div>
            <ProbBar label="" prob={data.ggProb} valueText="" colorClass={data.gg === "YES" ? "bg-emerald-400" : "bg-rose-400"} />
          </div>

          <div className="border-t border-white/6 pt-3 space-y-3">
            <div>
              <div className="flex items-center justify-between mb-1.5">
                <p className="text-xs text-slate-500 font-medium">Over 1.5 Goals</p>
                <div className="text-right">
                  <span className={cn("text-[10px] font-bold px-1.5 py-0.5 rounded-md uppercase block mb-0.5",
                    data.ov15 === "YES" ? "bg-emerald-400/12 text-emerald-400" : "bg-rose-400/12 text-rose-400"
                  )}>{data.ov15}</span>
                  <span className="text-white/70 text-xs font-bold">{(data.ov15Prob * 100).toFixed(1)}%</span>
                </div>
              </div>
              <ProbBar label="" prob={data.ov15Prob} valueText="" colorClass={data.ov15 === "YES" ? "bg-emerald-400" : "bg-rose-400"} />
            </div>

            <div>
              <div className="flex items-center justify-between mb-1.5">
                <p className="text-xs text-slate-500 font-medium">Win to Nil</p>
                <div className="text-right">
                  <span className={cn(
                    "text-[10px] font-bold px-1.5 py-0.5 rounded-md uppercase block mb-0.5",
                    data.wtnPick === "NONE"
                      ? "bg-slate-400/15 text-slate-300"
                      : "bg-primary/15 text-primary"
                  )}>{data.wtn}</span>
                  <span className="text-white/70 text-xs font-bold">{(data.wtnProb * 100).toFixed(1)}%</span>
                </div>
              </div>
              <ProbBar
                label=""
                prob={data.wtnProb}
                valueText=""
                colorClass={data.wtnPick === "NONE" ? "bg-slate-400" : "bg-primary"}
              />
            </div>
          </div>

          <div className="mt-auto pt-3 border-t border-white/6">
            <p className="text-[10px] text-slate-600 leading-relaxed">
              Goal markets computed from independent Poisson λ — no correct-score distortion.
            </p>
          </div>
        </GlassCard>
      </div>

      {/* Head to Head */}
      {data.h2hRecords && data.h2hRecords.length > 0 && data.h2hSummary && (() => {
        const s = data.h2hSummary!;
        const recs = data.h2hRecords!;
        const hWins  = Math.round(s.hw * s.games);
        const draws  = Math.round(s.dr * s.games);
        const aWins  = Math.round(s.aw * s.games);
        return (
          <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.4, delay: 0.15 }}>
            <GlassCard className="p-5">
              {/* Header */}
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-2">
                  <Swords className="w-3.5 h-3.5 text-slate-500" />
                  <p className="text-[10px] text-slate-500 uppercase tracking-widest font-medium">
                    Head to Head · Last {s.games} meeting{s.games !== 1 ? "s" : ""}
                  </p>
                </div>
                <span className="text-[10px] text-slate-600 font-medium bg-white/4 border border-white/8 px-2 py-0.5 rounded-md">
                  {s.avgGoals.toFixed(1)} goals/game
                </span>
              </div>

              {/* Record tally */}
              <div className="flex items-center gap-2 mb-5">
                <div className="flex-1 flex flex-col items-center gap-1 py-2.5 rounded-xl bg-primary/8 border border-primary/20">
                  <span className="text-2xl font-black font-display text-primary leading-none">{hWins}</span>
                  <span className="text-[9px] text-slate-500 uppercase tracking-widest font-medium truncate max-w-full px-1 text-center">{homeName}</span>
                </div>
                <div className="flex flex-col items-center gap-1 px-4 py-2.5 rounded-xl bg-white/4 border border-white/8">
                  <span className="text-2xl font-black font-display text-slate-400 leading-none">{draws}</span>
                  <span className="text-[9px] text-slate-600 uppercase tracking-widest font-medium">Draw</span>
                </div>
                <div className="flex-1 flex flex-col items-center gap-1 py-2.5 rounded-xl bg-amber-500/8 border border-amber-500/20">
                  <span className="text-2xl font-black font-display text-amber-400 leading-none">{aWins}</span>
                  <span className="text-[9px] text-slate-500 uppercase tracking-widest font-medium truncate max-w-full px-1 text-center">{awayName}</span>
                </div>
              </div>

              {/* Match list */}
              <div className="space-y-1.5">
                {recs.map((r, i) => {
                  const hWon = r.hg > r.ag;
                  const aWon = r.ag > r.hg;
                  const isDraw = r.hg === r.ag;
                  return (
                    <motion.div
                      key={i}
                      initial={{ opacity: 0, x: -6 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ duration: 0.2, delay: i * 0.04 }}
                      className="flex items-center gap-3 px-3 py-2 rounded-lg bg-white/3 hover:bg-white/5 border border-white/5 transition-colors"
                    >
                      <span className="text-[10px] text-slate-600 font-medium w-20 shrink-0">{r.date}</span>
                      <span className={cn("text-xs font-semibold flex-1 text-right truncate", hWon ? "text-white" : "text-slate-500")}>{r.home}</span>
                      <div className={cn(
                        "flex items-center gap-1 px-2.5 py-1 rounded-lg shrink-0 text-sm font-black font-display border",
                        isDraw ? "bg-slate-700/40 border-white/10 text-slate-300"
                        : hWon ? "bg-primary/15 border-primary/30 text-primary"
                        : "bg-amber-500/15 border-amber-500/30 text-amber-400"
                      )}>
                        <span>{r.hg}</span>
                        <span className="text-slate-600 text-xs font-bold">–</span>
                        <span>{r.ag}</span>
                      </div>
                      <span className={cn("text-xs font-semibold flex-1 truncate", aWon ? "text-white" : "text-slate-500")}>{r.away}</span>
                    </motion.div>
                  );
                })}
              </div>
            </GlassCard>
          </motion.div>
        );
      })()}

      {/* Model context */}
      {data.warnings && data.warnings.length > 0 && (
        <GlassCard className="p-5 border border-primary/15 bg-primary/5">
          <div className="flex items-center gap-2 mb-3">
            <Sparkles className="w-4 h-4 text-primary shrink-0" />
            <p className="text-primary text-sm font-semibold">Model Context</p>
          </div>
          <ul className="grid grid-cols-1 md:grid-cols-2 gap-2">
            {data.warnings.map((w, i) => (
              <li key={i} className="flex items-start gap-2 text-sm text-slate-400">
                <span className="text-primary/60 mt-0.5 shrink-0">—</span>{w}
              </li>
            ))}
          </ul>
        </GlassCard>
      )}
    </div>
  );
}
