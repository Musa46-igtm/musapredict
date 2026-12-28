import React from "react";
import { motion } from "framer-motion";
import { formatProb } from "@/lib/utils";

interface StackedProbBarProps {
  hw: number;
  dr: number;
  aw: number;
  homeName: string;
  awayName: string;
}

export function StackedProbBar({ hw, dr, aw, homeName, awayName }: StackedProbBarProps) {
  return (
    <div className="w-full mt-4">
      <div className="flex justify-between text-xs text-muted-foreground mb-2 uppercase font-medium">
        <span>{homeName} Win</span>
        <span>Draw</span>
        <span>{awayName} Win</span>
      </div>
      <div className="h-3 w-full flex bg-muted rounded-full overflow-hidden border border-border shadow-inner">
        <motion.div
          initial={{ width: 0 }}
          animate={{ width: `${hw * 100}%` }}
          transition={{ duration: 1, ease: "easeOut" }}
          className="h-full bg-primary"
          title={`Home: ${formatProb(hw)}`}
        />
        <motion.div
          initial={{ width: 0 }}
          animate={{ width: `${dr * 100}%` }}
          transition={{ duration: 1, delay: 0.1, ease: "easeOut" }}
          className="h-full bg-muted-foreground"
          title={`Draw: ${formatProb(dr)}`}
        />
        <motion.div
          initial={{ width: 0 }}
          animate={{ width: `${aw * 100}%` }}
          transition={{ duration: 1, delay: 0.2, ease: "easeOut" }}
          className="h-full bg-accent"
          title={`Away: ${formatProb(aw)}`}
        />
      </div>
      <div className="flex justify-between text-xs mt-1.5 text-muted-foreground">
        <span>{formatProb(hw)}</span>
        <span>{formatProb(dr)}</span>
        <span>{formatProb(aw)}</span>
      </div>
    </div>
  );
}
