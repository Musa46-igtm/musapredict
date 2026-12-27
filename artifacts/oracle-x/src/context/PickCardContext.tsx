import React, { createContext, useContext, useState, useCallback } from "react";

export interface MatchPick {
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

interface PickCardState {
  picks: MatchPick[];
  isOpen: boolean;
  addPick: (pick: MatchPick) => void;
  removePick: (id: string) => void;
  clearCard: () => void;
  openCard: () => void;
  closeCard: () => void;
  hasPick: (id: string) => boolean;
}

const PickCardContext = createContext<PickCardState | null>(null);

export function PickCardProvider({ children }: { children: React.ReactNode }) {
  const [picks, setPicks] = useState<MatchPick[]>([]);
  const [isOpen, setIsOpen] = useState(false);

  const addPick    = useCallback((pick: MatchPick) => {
    setPicks(p => p.some(x => x.id === pick.id) ? p : [...p, pick]);
  }, []);
  const removePick = useCallback((id: string) => setPicks(p => p.filter(x => x.id !== id)), []);
  const clearCard  = useCallback(() => setPicks([]), []);
  const openCard   = useCallback(() => setIsOpen(true), []);
  const closeCard  = useCallback(() => setIsOpen(false), []);
  const hasPick    = useCallback((id: string) => picks.some(x => x.id === id), [picks]);

  return (
    <PickCardContext.Provider value={{ picks, isOpen, addPick, removePick, clearCard, openCard, closeCard, hasPick }}>
      {children}
    </PickCardContext.Provider>
  );
}

export function usePickCard() {
  const ctx = useContext(PickCardContext);
  if (!ctx) throw new Error("usePickCard must be inside PickCardProvider");
  return ctx;
}
