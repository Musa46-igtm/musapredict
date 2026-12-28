import React, { useRef, useState } from "react";
import { PredictResponse } from "@workspace/api-client-react";
import { GlassCard } from "./ui/GlassCard";
import { StackedProbBar } from "./StackedProbBar";
import {
  Flame, Crosshair, Download, Loader2, Swords, Sparkles,
  Copy, ClipboardCheck,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { motion } from "framer-motion";
import { toPng } from "html-to-image";

interface PredictionCardProps {
  data: PredictResponse;
  homeName: string;
  awayName: string;
}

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
              ? "bg-success/20 text-success border-success/30"
              : r === "D"
              ? "bg-muted text-muted-foreground border-slate-500/30"
              : "bg-destructive/20 text-destructive border-destructive/30"
          )}
        >
          {r}
        </span>
      ))}
    </div>
  );
}

export function PredictionCard({ data, homeName, awayName }: PredictionCardProps) {
  const cardRef = useRef<HTMLDivElement>(null);
  const [sharing, setSharing] = useState(false);
  const [copied, setCopied] = useState(false);


  const handleShare = async () => {
    if (!cardRef.current || sharing) return;
    setSharing(true);
    try {
      const dataUrl = await toPng(cardRef.current, {
        backgroundColor: getComputedStyle(document.body).backgroundColor,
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
      `📊 Home ${(data.hw * 100).toFixed(0)}% | Draw ${(data.dr * 100).toFixed(0)}% | Away ${(data.aw * 100).toFixed(0)}%`,
      `📈 xG: ${data.hXg.toFixed(2)} vs ${data.aXg.toFixed(2)}`,
      data.shotHistoryUsed ? "Expected goals include recent shots on target." : "",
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

  return (
    <div ref={cardRef} className="w-full max-w-4xl mx-auto space-y-4">

      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="min-w-0 break-words font-display text-xl font-extrabold tracking-tight">{homeName} vs {awayName}</h2>
        <div className="flex flex-col items-end gap-1.5 shrink-0">
          {/* Tags */}
          <div className="flex items-center gap-1.5 flex-wrap justify-end">
            {data.isDerby && (
              <div className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-destructive/12 border border-destructive/30 text-destructive text-[10px] font-bold">
                <Flame className="w-2.5 h-2.5" /> Derby
              </div>
            )}
            {data.isSimulation && (
              <div className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-primary/12 border border-primary/30 text-primary text-[10px] font-bold">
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
                  ? "bg-success/15 text-success border-success/30"
                  : "bg-foreground/5 text-muted-foreground border-border hover:bg-foreground/8 hover:text-foreground hover:border-border"
              )}
              title="Copy summary"
            >
              {copied ? <><ClipboardCheck className="w-3.5 h-3.5" /> Copied!</> : <><Copy className="w-3.5 h-3.5" /> Copy</>}
            </motion.button>
            <motion.button
              onClick={handleShare}
              whileTap={{ scale: 0.95 }}
              disabled={sharing}
              className="flex items-center gap-1 px-2 py-1.5 rounded-lg font-semibold text-[10px] sm:text-xs border transition-all duration-200 bg-foreground/5 text-muted-foreground border-border hover:bg-foreground/8 hover:text-foreground hover:border-border disabled:opacity-50"
              title="Save as image"
            >
              {sharing ? <><Loader2 className="w-3.5 h-3.5 animate-spin" /> Saving…</> : <><Download className="w-3.5 h-3.5" /> Save</>}
            </motion.button>
          </div>
        </div>
      </div>

      <div className="rounded-xl border border-border bg-white/[0.03] px-3 py-2.5 text-[10px] sm:text-xs text-muted-foreground flex flex-wrap items-center gap-x-4 gap-y-1">
        <span>Model: <strong className="text-foreground">{data.modelVersion || "Oracle X"}</strong></span>
        <span>Sample: <strong className="text-foreground">{data.sampleDepth?.homeMatches ?? "—"}/{data.sampleDepth?.awayMatches ?? "—"} matches</strong></span>
        {data.dataAsOf && <span>Latest result in feed: <time dateTime={data.dataAsOf}>{data.dataAsOf.slice(0, 10)}</time></span>}
        <span>Calibration: <strong className="text-warning">{data.calibrationStatus === "FOUNDATION_PENDING_OUT_OF_SAMPLE_REPORT" ? "Live model not yet validated" : "Status unavailable"}</strong></span>
        <span className="text-muted-foreground">Probabilities are estimates, not guarantees.</span>
      </div>

      {/* Narrative + Win probabilities */}
      <GlassCard className="p-6 flex flex-col gap-6">
        <div>
          <p className="text-[10px] text-muted-foreground uppercase tracking-widest font-medium mb-2">Match Analysis</p>
          <p className="text-base leading-relaxed text-foreground font-medium">{data.story}</p>
        </div>
        <div className="pt-5 border-t border-border">
          <div className="flex justify-between items-center text-center gap-4">

            {/* Home team */}
            <div className="min-w-0 flex-1">
              <p className="text-[10px] text-muted-foreground uppercase tracking-widest mb-1">Home</p>
              <p className="text-sm font-bold text-foreground break-words">{homeName}</p>
              <FormDots form={data.homeForm} side="home" />
              <p className="mt-2 text-3xl font-black text-primary font-display">{data.hXg.toFixed(2)}</p>
              <p className="text-[10px] text-muted-foreground font-medium mt-0.5 uppercase tracking-widest">xG</p>
              {data.eloHome != null && (
                <p className="text-[10px] text-muted-foreground mt-1 font-medium">Elo {data.eloHome}</p>
              )}
            </div>

            <div className="text-muted-foreground font-bold shrink-0">vs</div>

            {/* Away team */}
            <div className="min-w-0 flex-1">
              <p className="text-[10px] text-muted-foreground uppercase tracking-widest mb-1">Away</p>
              <p className="text-sm font-bold text-foreground break-words">{awayName}</p>
              <FormDots form={data.awayForm} side="away" />
              <p className="mt-2 text-3xl font-black text-accent font-display">{data.aXg.toFixed(2)}</p>
              <p className="text-[10px] text-muted-foreground font-medium mt-0.5 uppercase tracking-widest">xG</p>
              {data.eloAway != null && (
                <p className="text-[10px] text-muted-foreground mt-1 font-medium">Elo {data.eloAway}</p>
              )}
            </div>

          </div>
          {data.shotHistoryUsed && (
            <p className="mt-3 text-center text-xs text-muted-foreground">
              Expected goals include recent shots on target created and allowed.
            </p>
          )}
          <StackedProbBar hw={data.hw} dr={data.dr} aw={data.aw} homeName={homeName} awayName={awayName} />
        </div>
      </GlassCard>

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
                  <Swords className="w-3.5 h-3.5 text-muted-foreground" />
                  <p className="text-[10px] text-muted-foreground uppercase tracking-widest font-medium">
                    Head to Head · Last {s.games} meeting{s.games !== 1 ? "s" : ""}
                  </p>
                </div>
                <span className="text-[10px] text-muted-foreground font-medium bg-foreground/4 border border-border px-2 py-0.5 rounded-md">
                  {s.avgGoals.toFixed(1)} goals/game
                </span>
              </div>

              {/* Record tally */}
              <div className="flex items-center gap-2 mb-5">
                <div className="flex-1 flex flex-col items-center gap-1 py-2.5 rounded-xl bg-primary/8 border border-primary/20">
                  <span className="text-2xl font-black font-display text-primary leading-none">{hWins}</span>
                  <span className="text-[9px] text-muted-foreground uppercase tracking-widest font-medium truncate max-w-full px-1 text-center">{homeName}</span>
                </div>
                <div className="flex flex-col items-center gap-1 px-4 py-2.5 rounded-xl bg-foreground/4 border border-border">
                  <span className="text-2xl font-black font-display text-muted-foreground leading-none">{draws}</span>
                  <span className="text-[9px] text-muted-foreground uppercase tracking-widest font-medium">Draw</span>
                </div>
                <div className="flex-1 flex flex-col items-center gap-1 py-2.5 rounded-xl bg-accent/8 border border-accent/20">
                  <span className="text-2xl font-black font-display text-accent leading-none">{aWins}</span>
                  <span className="text-[9px] text-muted-foreground uppercase tracking-widest font-medium truncate max-w-full px-1 text-center">{awayName}</span>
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
                      className="grid grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-x-2 gap-y-1.5 rounded-lg border border-border bg-muted/45 px-2.5 py-2 transition-colors sm:grid-cols-[6rem_minmax(0,1fr)_auto_minmax(0,1fr)] sm:gap-x-3 sm:px-3"
                    >
                      <span className="col-span-3 text-[11px] font-medium text-muted-foreground sm:col-span-1">{r.date}</span>
                      <span className={cn("break-words text-right text-xs font-semibold", hWon ? "text-foreground" : "text-muted-foreground")}>{r.home}</span>
                      <div className={cn(
                        "flex items-center gap-1 px-2.5 py-1 rounded-lg shrink-0 text-sm font-black font-display border",
                        isDraw ? "bg-muted border-border text-foreground"
                        : hWon ? "bg-primary/15 border-primary/30 text-primary"
                        : "bg-accent/15 border-accent/30 text-accent"
                      )}>
                        <span>{r.hg}</span>
                        <span className="text-muted-foreground text-xs font-bold">–</span>
                        <span>{r.ag}</span>
                      </div>
                      <span className={cn("break-words text-xs font-semibold", aWon ? "text-foreground" : "text-muted-foreground")}>{r.away}</span>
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
              <li key={i} className="flex items-start gap-2 text-sm text-muted-foreground">
                <span className="text-primary/60 mt-0.5 shrink-0">—</span>{w}
              </li>
            ))}
          </ul>
        </GlassCard>
      )}
    </div>
  );
}
