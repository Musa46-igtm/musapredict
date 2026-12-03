import React, { createContext, useContext, useState, useCallback } from "react";

export interface SlipPick {
  id: string;
  home: string;
  away: string;
  league: string;
  dc: string;
  dcProb: number;
  rating: string;
  hXg: number;
  aXg: number;
  ov15: string;
  ov15Prob: number;
  gg: string;
  warnings: string[];
  hw: number;
  dr: number;
  aw: number;
}

interface BetSlipState {
  picks: SlipPick[];
  isOpen: boolean;
  addPick: (pick: SlipPick) => void;
  removePick: (id: string) => void;
  clearSlip: () => void;
  openSlip: () => void;
  closeSlip: () => void;
  hasPick: (id: string) => boolean;
}

const BetSlipContext = createContext<BetSlipState | null>(null);

export function BetSlipProvider({ children }: { children: React.ReactNode }) {
  const [picks, setPicks] = useState<SlipPick[]>([]);
  const [isOpen, setIsOpen] = useState(false);

  const addPick    = useCallback((pick: SlipPick) => {
    setPicks(p => p.some(x => x.id === pick.id) ? p : [...p, pick]);
  }, []);
  const removePick = useCallback((id: string) => setPicks(p => p.filter(x => x.id !== id)), []);
  const clearSlip  = useCallback(() => setPicks([]), []);
  const openSlip   = useCallback(() => setIsOpen(true), []);
  const closeSlip  = useCallback(() => setIsOpen(false), []);
  const hasPick    = useCallback((id: string) => picks.some(x => x.id === id), [picks]);

  return (
    <BetSlipContext.Provider value={{ picks, isOpen, addPick, removePick, clearSlip, openSlip, closeSlip, hasPick }}>
      {children}
    </BetSlipContext.Provider>
  );
}

export function useBetSlip() {
  const ctx = useContext(BetSlipContext);
  if (!ctx) throw new Error("useBetSlip must be inside BetSlipProvider");
  return ctx;
}
