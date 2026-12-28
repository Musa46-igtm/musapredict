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
  const outcomes = [
    { id: "home", label: `${homeName} win`, value: hw, color: "bg-primary" },
    { id: "draw", label: "Draw", value: dr, color: "bg-muted-foreground" },
    { id: "away", label: `${awayName} win`, value: aw, color: "bg-accent" },
  ];
  return (
    <div className="mt-5 min-w-0">
      <div className="flex h-2 overflow-hidden rounded-full bg-muted" aria-hidden="true">
        {outcomes.map(({ id, value, color }) => (
          <motion.div key={id} initial={{ width: 0 }} animate={{ width: `${value * 100}%` }}
            className={color} transition={{ duration: 0.5, ease: "easeOut" }} />
        ))}
      </div>
      <ul className="mt-3 grid grid-cols-3 gap-2">
        {outcomes.map(({ id, label, value, color }) => (
          <li key={id} className="min-w-0 rounded-xl border border-border p-2 sm:p-3">
            <span className="block break-words text-xs leading-tight text-muted-foreground">{label}</span>
            <span className="mt-1 flex items-center gap-1.5 text-base font-bold tabular-nums sm:text-xl">
              <span className={`size-1.5 shrink-0 rounded-full ${color}`} aria-hidden="true" />
              {formatProb(value)}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
