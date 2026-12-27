import React from "react";
import { motion, AnimatePresence } from "framer-motion";
import { X, Trash2, ShieldCheck, AlertTriangle, Zap, Trophy, TrendingUp, BarChart3 } from "lucide-react";
import { usePickCard, MatchPick } from "@/context/PickCardContext";
import { cn } from "@/lib/utils";

const ratingIcon = {
  LOCK:  { Icon: ShieldCheck, color: "text-emerald-400", label: "Strong signal" },
  GOOD:  { Icon: Trophy,      color: "text-amber-400",   label: "Good signal" },
  RISKY: { Icon: Zap,         color: "text-orange-300", label: "Caution" },
  TRAP:  { Icon: AlertTriangle,color: "text-rose-300",   label: "Long shot" },
};

function SlipCard({ pick, onRemove }: { pick: SlipPick; onRemove: () => void }) {
  const cfg = ratingIcon[pick.rating as keyof typeof ratingIcon] ?? ratingIcon.RISKY;
  const Icon = cfg.Icon;
  return (
    <div className="relative bg-white/4 hover:bg-white/6 border border-white/8 rounded-xl p-4 transition-colors">
      <div className="flex items-start justify-between gap-3 mb-3">
        <div className="flex-1 min-w-0">
          <p className="text-white font-semibold text-sm truncate">{pick.home} <span className="text-slate-500">vs</span> {pick.away}</p>
          <p className="text-slate-500 text-xs uppercase tracking-widest mt-0.5">{pick.league}</p>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <Icon className={cn("w-4 h-4", cfg.color)} />
          <button onClick={onRemove} className="text-slate-600 hover:text-rose-400 transition-colors">
            <X className="w-4 h-4" />
          </button>
        </div>
      </div>

      <div className="flex items-center justify-between">
        <div>
          <p className="text-[10px] text-slate-600 uppercase tracking-widest">Pick</p>
          <p className="text-primary text-sm font-bold">{pick.dc}</p>
        </div>
        <div className="text-right">
          <p className="text-[10px] text-slate-600 uppercase tracking-widest">Probability</p>
          <p className="text-white font-bold text-lg">{(pick.dcProb * 100).toFixed(0)}%</p>
        </div>
      </div>

      {pick.rating === "TRAP" && (
        <div className="mt-2 text-xs text-rose-400 bg-rose-500/10 border border-rose-500/20 rounded-lg px-3 py-1.5">
          ⚠ Long shot — consider removing from collection
        </div>
      )}
    </div>
  );
}

function SlipAnalysis({ picks }: { picks: SlipPick[] }) {
  if (picks.length === 0) return null;

  const combined = picks.reduce((acc, p) => acc * p.dcProb, 1);
  const trapCount  = picks.filter(p => p.rating === "TRAP").length;
  const riskyCount = picks.filter(p => p.rating === "RISKY").length;
  const lockCount  = picks.filter(p => p.rating === "LOCK").length;

  let slipRating = "GOOD";
  let ratingColor = "text-amber-400";
  let ratingNote  = "Decent collection";
  if (trapCount > 0) {
    slipRating = "TRAP"; ratingColor = "text-rose-400";
    ratingNote = `${trapCount} long shot${trapCount > 1 ? "s" : ""} detected — higher risk`;
  } else if (riskyCount >= picks.length / 2) {
    slipRating = "RISKY"; ratingColor = "text-orange-300";
    ratingNote = "Too many cautious picks";
  } else if (lockCount === picks.length) {
    slipRating = "LOCK"; ratingColor = "text-emerald-400";
    ratingNote = "All strong — solid collection";
  }

  return (
    <div className="border-t border-white/8 pt-4 space-y-4">
      <div className="flex items-center gap-2 mb-2">
        <BarChart3 className="w-4 h-4 text-slate-400" />
        <p className="text-xs text-slate-400 uppercase tracking-widest font-medium">Slip Analysis</p>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div className="bg-white/4 rounded-xl p-3 text-center">
          <p className="text-[10px] text-slate-500 uppercase tracking-widest mb-1">Combined</p>
          <p className="text-white font-bold text-xl">{(combined * 100).toFixed(1)}%</p>
          <p className="text-slate-600 text-[10px] mt-0.5">Combined prob</p>
        </div>
        <div className="bg-white/4 rounded-xl p-3 text-center">
          <p className="text-[10px] text-slate-500 uppercase tracking-widest mb-1">Slip Rating</p>
          <p className={cn("font-bold text-base", ratingColor)}>{slipRating}</p>
          <p className="text-slate-600 text-[10px] mt-0.5">{picks.length} picks</p>
        </div>
      </div>

      <p className="text-xs text-slate-500 text-center">{ratingNote}</p>

      {/* Pick breakdown */}
      <div className="flex items-center justify-center gap-4 text-xs">
        <span className="flex items-center gap-1.5 text-emerald-400"><ShieldCheck className="w-3 h-3" />{lockCount} lock</span>
        <span className="flex items-center gap-1.5 text-amber-400"><Trophy className="w-3 h-3" />{picks.filter(p=>p.rating==="GOOD").length} good</span>
        <span className="flex items-center gap-1.5 text-orange-300"><Zap className="w-3 h-3" />{riskyCount} risky</span>
        <span className="flex items-center gap-1.5 text-rose-400"><AlertTriangle className="w-3 h-3" />{trapCount} trap</span>
      </div>
    </div>
  );
}

export function PickCardDrawer() {
  const { picks, isOpen, closeCard, removePick, clearCard } = usePickCard();

  return (
    <AnimatePresence>
      {isOpen && (
        <>
          {/* Backdrop */}
          <motion.div
            key="backdrop"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={closeCard}
            className="fixed inset-0 bg-black/60 backdrop-blur-sm z-40"
          />

          {/* Drawer */}
          <motion.div
            key="drawer"
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", damping: 28, stiffness: 300 }}
             className="fixed right-0 top-0 bottom-0 w-full max-w-sm z-50 flex flex-col bg-[#171512] border-l border-white/8 shadow-2xl"
          >
            {/* Header */}
            <div className="flex items-center justify-between px-5 py-4 border-b border-white/8">
              <div className="flex items-center gap-2">
                <TrendingUp className="w-5 h-5 text-primary" />
                <h2 className="text-white font-bold text-base tracking-wide">Pick Card</h2>
                {picks.length > 0 && (
                  <span className="w-5 h-5 bg-primary text-primary-foreground text-[10px] font-bold rounded-full flex items-center justify-center">
                    {picks.length}
                  </span>
                )}
              </div>
              <div className="flex items-center gap-2">
                {picks.length > 0 && (
                  <button
                    onClick={clearCard}
                    className="text-slate-500 hover:text-rose-400 transition-colors p-1"
                    title="Clear slip"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                )}
                <button onClick={closeCard} className="text-slate-400 hover:text-white transition-colors p-1">
                  <X className="w-5 h-5" />
                </button>
              </div>
            </div>

            {/* Content */}
            <div className="flex-1 overflow-y-auto px-4 py-4 space-y-3">
              {picks.length === 0 ? (
                <div className="flex flex-col items-center justify-center h-full text-center py-16">
                  <div className="w-14 h-14 bg-white/4 rounded-2xl flex items-center justify-center mb-4">
                    <TrendingUp className="w-7 h-7 text-slate-600" />
                  </div>
                  <p className="text-slate-400 font-semibold mb-1">Card is empty</p>
                  <p className="text-slate-600 text-sm">Run a prediction and tap "Add to Card" to build your collection</p>
                </div>
              ) : (
                picks.map(pick => (
                  <SlipCard
                    key={pick.id}
                    pick={pick}
                    onRemove={() => removePick(pick.id)}
                  />
                ))
              )}
            </div>

            {/* Footer analysis */}
            {picks.length > 0 && (
              <div className="px-4 pb-6 pt-2">
                <SlipAnalysis picks={picks} />
              </div>
            )}
          </motion.div>
        </>
      )}
    </AnimatePresence>
  );
}
