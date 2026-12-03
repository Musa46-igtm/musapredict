import React from "react";
import { motion } from "framer-motion";
import { formatProb } from "@/lib/utils";

interface ProbBarProps {
  label: string;
  prob: number; // 0 to 1
  colorClass?: string;
  valueText?: string;
}

export function ProbBar({ label, prob, colorClass = "bg-primary", valueText }: ProbBarProps) {
  return (
    <div className="w-full">
      <div className="flex justify-between items-end mb-1.5">
        <span className="text-sm font-medium text-slate-300 uppercase tracking-wider">{label}</span>
        <span className="text-sm font-bold text-white">{valueText || formatProb(prob)}</span>
      </div>
      <div className="h-2 w-full bg-slate-800/80 rounded-full overflow-hidden border border-white/5">
        <motion.div
          initial={{ width: 0 }}
          animate={{ width: `${Math.max(0, Math.min(100, prob * 100))}%` }}
          transition={{ duration: 1, delay: 0.2, ease: "easeOut" }}
          className={`h-full ${colorClass} rounded-full`}
        />
      </div>
    </div>
  );
}
