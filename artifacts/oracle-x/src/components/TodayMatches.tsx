import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { GlassCard } from "@/components/ui/GlassCard";
import { MatchTeamNews } from "@/components/MatchTeamNews";
import {
  Calendar, Clock, RefreshCw, TrendingUp, Sparkles,
  AlertCircle, Database, Search, X, Calculator,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { motion, AnimatePresence } from "framer-motion";
import { predict } from "@workspace/api-client-react";

// ── League detection ──────────────────────────────────────────────────────────
const LEAGUE_NAME_MAP: Record<string, string> = {
  "english premier league": "england",
  "premier league": "england",
  "english championship": "championship",
  "championship": "championship",
  "german bundesliga": "germany",
  "bundesliga": "germany",
  "italian serie a": "italy",
  "serie a": "italy",
  "spanish la liga": "spain",
  "la liga": "spain",
  "french ligue 1": "france",
  "ligue 1": "france",
  "dutch eredivisie": "netherlands",
  "eredivisie": "netherlands",
  "super lig": "turkey",
  "turkish super lig": "turkey",
  "turkish süper lig": "turkey",
  "portuguese primeira liga": "portugal",
  "primeira liga": "portugal",
  "scottish premiership": "scotland",
  "scottish premier league": "scotland",
  "belgian pro league": "belgium",
  "belgian first division a": "belgium",
  "greek super league": "greece",
  "super league greece": "greece",
  "uefa champions league": "ucl",
  "champions league": "ucl",
};

function detectLeague(leagueName: string): string | null {
  const lower = leagueName.toLowerCase();
  for (const [key, id] of Object.entries(LEAGUE_NAME_MAP)) {
    if (lower.includes(key)) return id;
  }
  return null;
}

const FIXTURE_TEAM_NAMES: Record<string, string> = {
  "manchester united": "Man United",
  "manchester city": "Man City",
  "newcastle united": "Newcastle",
  "nottingham forest": "Nott'm Forest",
  "tottenham hotspur": "Tottenham",
  "brighton and hove albion": "Brighton",
  "brighton & hove albion": "Brighton",
  "leeds united": "Leeds",
  "ipswich town": "Ipswich",
  "hull city": "Hull",
  "coventry city": "Coventry",
};

function normalizeTeam(name: string): string {
  const trimmed = name.replace(/\s+(F\.?C\.?|A\.?F\.?C\.?|S\.?C\.?|R\.?C\.?)\.?\s*$/i, "").trim();
  return FIXTURE_TEAM_NAMES[trimmed.toLowerCase()] || trimmed;
}

// ── Types ─────────────────────────────────────────────────────────────────────
interface MatchEvent {
  idEvent: string;
  strEvent: string;
  strHomeTeam: string;
  strAwayTeam: string;
  strLeague: string;
  strTime: string;
  dateEvent?: string;
  strStatus: string;
  intHomeScore: string | null;
  intAwayScore: string | null;
}

function lagosDate(offsetDays = 0): string {
  const now = new Date();
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Africa/Lagos",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(now);
  const year = Number(parts.find(p => p.type === "year")?.value);
  const month = Number(parts.find(p => p.type === "month")?.value);
  const day = Number(parts.find(p => p.type === "day")?.value);
  const date = new Date(Date.UTC(year, month - 1, day + offsetDays));
  return date.toISOString().slice(0, 10);
}

interface PredResult {
  homeWin: number;
  draw: number;
  awayWin: number;
  hXg: number;
  aXg: number;
  insight: string;
  shotHistoryUsed?: boolean;
}

type CardState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "done"; data: PredResult }
  | { status: "error"; msg: string };

interface TodayMatchesProps {
  onMathPredict?: (leagueId: string, home: string, away: string) => void;
}

// ── Main component ────────────────────────────────────────────────────────────
export function TodayMatches({ onMathPredict }: TodayMatchesProps) {
  const [dayOffset, setDayOffset] = useState(0);
  const [cards, setCards] = useState<Record<string, CardState>>({});
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const [search, setSearch] = useState("");

  const date = lagosDate(dayOffset);
  const fixtureQuery = useQuery({
    queryKey: ["fixtures", date],
    staleTime: 120_000,
    queryFn: async ({ signal }) => {
      // The public day feed is capped. Ask for a separate Premier League
      // selection so supported match analysis and pre-match team news are reachable.
      const requests = ["", "4328"].map(async (league) => {
        const params = new URLSearchParams({ d: date, s: "Soccer" });
        if (league) params.set("l", league);
        const response = await fetch(`https://www.thesportsdb.com/api/v1/json/123/eventsday.php?${params}`, { signal });
        if (!response.ok) throw new Error("Fixtures request failed");
        const body = await response.json();
        return Array.isArray(body.events) ? body.events as MatchEvent[] : [];
      });
      const responses = await Promise.allSettled(requests);
      if (responses.every((response) => response.status === "rejected")) {
        throw new Error("Fixtures are unavailable right now.");
      }
      const events = responses.flatMap((response) => response.status === "fulfilled" ? response.value : []);
      const unique = new Map(events.filter((event) => event?.idEvent).map((event) => [event.idEvent, event]));
      return Array.from(unique.values()).sort((a, b) =>
        (a.strTime || "99:99").localeCompare(b.strTime || "99:99")
      );
    },
  });
  const matches = fixtureQuery.data ?? [];
  const fetchMatches = () => void fixtureQuery.refetch();
  const dayControls = (
    <div aria-label="Fixture date" className="mb-5 inline-flex rounded-xl border border-border bg-muted p-1">
      {["Today", "Tomorrow"].map((label, offset) => (
        <button key={label} type="button" aria-pressed={dayOffset === offset}
          className={cn("min-h-10 rounded-lg px-4 text-sm font-semibold", dayOffset === offset ? "bg-primary text-primary-foreground" : "text-muted-foreground hover:bg-card")}
          onClick={() => setDayOffset(offset)}>{label}</button>
      ))}
    </div>
  );

  const filteredMatches = matches?.filter(m => {
    if (!search.trim()) return true;
    const q = search.toLowerCase();
    return (
      m.strHomeTeam.toLowerCase().includes(q) ||
      m.strAwayTeam.toLowerCase().includes(q) ||
      m.strLeague.toLowerCase().includes(q)
    );
  });

  // ── Core predict logic ─────────────────────────────────────────────────────
  const runPredict = async (m: MatchEvent) => {
    setCards(prev => ({ ...prev, [m.idEvent]: { status: "loading" } }));
    setExpanded(prev => ({ ...prev, [m.idEvent]: true }));

    const leagueId = detectLeague(m.strLeague);

    try {
      // ── Step 1: Try Python backend (Bivariate Poisson + Elo) ──────────────
      let backendData: Awaited<ReturnType<typeof predict>> | null = null;

      if (leagueId) {
        for (const [home, away] of [
          [m.strHomeTeam, m.strAwayTeam],
          [normalizeTeam(m.strHomeTeam), normalizeTeam(m.strAwayTeam)],
        ]) {
          try {
            backendData = await predict({ league: leagueId, home, away });
            break;
          } catch { /* try next name format */ }
        }
      }

      if (!backendData) {
        throw new Error("No supported numerical prediction is available for this fixture.");
      }

      const homeWin = Math.round(backendData.hw * 100);
      const draw = Math.round(backendData.dr * 100);
      const result: PredResult = {
        homeWin,
        draw,
        awayWin: 100 - homeWin - draw,
        hXg: backendData.hXg,
        aXg: backendData.aXg,
        insight: backendData.story,
        shotHistoryUsed: backendData.shotHistoryUsed,
      };

      setCards(prev => ({ ...prev, [m.idEvent]: { status: "done", data: result } }));

    } catch (err) {
      console.error("[TodayMatches] prediction failed:", err);
      setCards(prev => ({
        ...prev,
        [m.idEvent]: {
          status: "error",
          msg: err instanceof Error ? err.message : "Analysis is unavailable. Please retry.",
        },
      }));
    }
  };

  // ── Loading skeleton ───────────────────────────────────────────────────────
  if (fixtureQuery.isPending) {
    return (
      <div className="w-full max-w-6xl mx-auto">
        {dayControls}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <div key={i} className="bg-card/40 border border-foreground/8 rounded-2xl p-5 animate-pulse">
              <div className="h-3 bg-foreground/10 rounded w-1/3 mb-4" />
              <div className="space-y-3 mb-6">
                <div className="h-5 bg-foreground/10 rounded w-4/5" />
                <div className="h-3 bg-foreground/6 rounded w-8 mx-auto" />
                <div className="h-5 bg-foreground/10 rounded w-3/4" />
              </div>
              <div className="h-10 bg-foreground/8 rounded-xl" />
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (fixtureQuery.isError) {
    return (
      <div className="w-full max-w-6xl mx-auto">
        {dayControls}
        <GlassCard className="p-8 border-destructive/20">
          <p className="text-destructive font-medium mb-4">Could not load fixtures.</p>
          <button onClick={fetchMatches} className="inline-flex items-center gap-2 px-5 py-2.5 bg-primary/10 hover:bg-primary/20 border border-primary/20 rounded-xl text-primary text-sm font-semibold transition-colors">
            <RefreshCw className="w-4 h-4" /> Retry
          </button>
        </GlassCard>
      </div>
    );
  }

  if (matches.length === 0) {
    return (
      <div className="w-full max-w-6xl mx-auto">
        {dayControls}
        <div className="py-12 text-center">
        <div className="w-16 h-16 rounded-full bg-primary/10 border border-primary/20 flex items-center justify-center mx-auto mb-4">
          <Calendar className="w-7 h-7 text-primary" />
        </div>
        <h3 className="text-lg font-bold text-foreground mb-2">No fixtures available</h3>
        <p className="text-muted-foreground text-sm">No fixtures were listed in the feed for this day. You can still analyze a match in Predict.</p>
        </div>
      </div>
    );
  }

  // ── Render ─────────────────────────────────────────────────────────────────
  return (
    <div className="w-full max-w-6xl mx-auto">
      {dayControls}
      {/* Header + search */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center gap-3 mb-4">
        <div className="flex items-center gap-2 shrink-0">
          <Calendar className="w-4 h-4 text-primary" />
          <span className="text-sm font-semibold text-foreground">{dayOffset === 0 ? "Today’s fixtures" : "Tomorrow’s fixtures"}</span>
          <span className="text-xs text-muted-foreground bg-foreground/6 px-2 py-0.5 rounded-full">
            {filteredMatches?.length ?? 0}/{matches.length}
          </span>
        </div>

        {/* Search */}
        <div className="relative flex-1 w-full sm:max-w-xs ml-auto">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-muted-foreground pointer-events-none" />
          <input
            type="text"
            value={search}
            onChange={e => setSearch(e.target.value)}
            placeholder="Search team or league…"
            className="w-full pl-8 pr-8 py-2 text-xs bg-foreground/5 border border-foreground/10 hover:border-foreground/20 focus:border-primary/40 rounded-xl text-foreground placeholder:text-muted-foreground outline-none transition-colors"
          />
          {search && (
            <button onClick={() => setSearch("")} className="absolute right-2.5 top-1/2 -translate-y-1/2 text-muted-foreground hover:text-foreground transition-colors">
              <X className="w-3.5 h-3.5" />
            </button>
          )}
        </div>

        <button onClick={fetchMatches} className="p-1.5 rounded-lg text-muted-foreground hover:text-foreground hover:bg-foreground/8 transition-colors shrink-0" title="Refresh">
          <RefreshCw className="w-3.5 h-3.5" />
        </button>
      </div>

      {/* Legend */}
      <div className="flex items-center gap-5 mb-5 px-0.5 flex-wrap">
        <div className="flex items-center gap-1.5">
          <Calculator className="w-3 h-3 text-success/70" />
          <span className="text-[10px] text-muted-foreground">Supported leagues → Poisson + Elo model</span>
        </div>
        <div className="flex items-center gap-1.5">
          <Sparkles className="w-3 h-3 text-primary/60" />
          <span className="text-[10px] text-muted-foreground">Predictions use the numerical model. Ask AI questions in AI Mode.</span>
        </div>
      </div>

      {filteredMatches?.length === 0 && search && (
        <div className="text-center py-12 text-muted-foreground text-sm">
          No matches found for "<span className="text-foreground">{search}</span>"
        </div>
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {filteredMatches?.map((m) => {
          const state: CardState = cards[m.idEvent] ?? { status: "idle" };
          const isFinished = m.strStatus === "Match Finished";
          const isExpanded = !!expanded[m.idEvent];
          const leagueId = detectLeague(m.strLeague);
          const isCompatible = leagueId !== null;

          return (
            <motion.div key={m.idEvent} layout className="group">
              <GlassCard className="p-5 border-foreground/8 hover:border-primary/30 transition-all duration-200 flex flex-col overflow-hidden">
                {/* League + time */}
                <div className="flex items-center justify-between mb-3 gap-2">
                  <span className="text-[10px] text-muted-foreground font-semibold uppercase tracking-wider truncate max-w-[140px]">
                    {m.strLeague}
                  </span>
                  <div className="flex items-center gap-1.5 shrink-0">
                    {isCompatible
                      ? <Database className="w-2.5 h-2.5 text-success/60" />
                      : <Sparkles className="w-2.5 h-2.5 text-primary/40" />}
                    {m.strTime && (
                      <div className="flex items-center gap-0.5">
                        <Clock className="w-3 h-3 text-muted-foreground/60" />
                        <span className="text-[10px] text-muted-foreground">{m.strTime}</span>
                      </div>
                    )}
                  </div>
                </div>

                {/* Teams */}
                <div className="flex-1 mb-4">
                  {isFinished && m.intHomeScore !== null && m.intAwayScore !== null ? (
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold text-foreground text-sm leading-snug truncate flex-1">{m.strHomeTeam}</span>
                      <span className="font-display font-black text-xl text-primary shrink-0 px-2">
                        {m.intHomeScore} – {m.intAwayScore}
                      </span>
                      <span className="font-bold text-foreground text-sm leading-snug truncate flex-1 text-right">{m.strAwayTeam}</span>
                    </div>
                  ) : (
                    <div className="space-y-2">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-foreground text-sm leading-snug">{m.strHomeTeam}</span>
                        <span className="text-[9px] text-muted-foreground font-semibold bg-foreground/5 px-1.5 py-0.5 rounded">HOME</span>
                      </div>
                      <div className="text-center text-muted-foreground/40 text-xs font-bold tracking-widest">VS</div>
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[9px] text-muted-foreground font-semibold bg-foreground/5 px-1.5 py-0.5 rounded">AWAY</span>
                        <span className="font-bold text-foreground text-sm leading-snug text-right">{m.strAwayTeam}</span>
                      </div>
                    </div>
                  )}
                </div>

                {/* Action area */}
                {state.status === "idle" && (
                  <div className="flex flex-col gap-2">
                    {/* We Advise Math — only for supported leagues */}
                    {isCompatible && onMathPredict && (
                      <button
                        onClick={() => onMathPredict(leagueId, normalizeTeam(m.strHomeTeam), normalizeTeam(m.strAwayTeam))}
                        className="w-full flex items-center justify-center gap-2 py-2.5 rounded-xl font-bold text-sm bg-success/10 text-success border border-success/25 hover:bg-success/20 hover:border-success/40 transition-all duration-200"
                      >
                        <Calculator className="w-4 h-4" />
                        We Advise Math
                      </button>
                    )}
                    {/* Numerical model analysis */}
                    <button
                      onClick={() => runPredict(m)}
                      className={cn(
                        "w-full flex items-center justify-center gap-2 py-2.5 rounded-xl font-semibold text-sm border transition-all duration-200",
                        isCompatible
                          ? "bg-primary/8 text-primary/80 border-primary/15 hover:bg-primary/15 hover:text-primary hover:border-primary/30"
                          : "bg-primary/10 text-primary border-primary/20 group-hover:bg-primary group-hover:text-primary-foreground group-hover:border-primary"
                      )}
                    >
                      <Calculator className="w-4 h-4" />
                      {isCompatible ? "Run Numerical Analysis" : "Numerical Analysis"}
                    </button>
                  </div>
                )}

                {state.status === "loading" && (
                  <div className="w-full flex items-center justify-center gap-2 py-2.5 rounded-xl bg-primary/10 border border-primary/20 text-primary text-sm font-semibold">
                    <Calculator className="w-4 h-4 animate-pulse" /> Calculating…
                  </div>
                )}

                {state.status === "error" && (
                  <div className="space-y-2">
                    <div className="flex items-center gap-2 py-2.5 px-3 rounded-xl bg-destructive/10 border border-destructive/20 text-destructive text-xs font-semibold">
                      <AlertCircle className="w-3.5 h-3.5 shrink-0" />
                      <span>{state.msg}</span>
                    </div>
                    <button onClick={() => runPredict(m)} className="w-full py-1.5 rounded-lg text-xs text-muted-foreground hover:text-foreground border border-foreground/10 hover:border-foreground/20 transition-colors">
                      Retry
                    </button>
                  </div>
                )}

                {/* Result panel */}
                <AnimatePresence>
                  {state.status === "done" && (
                    <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }} exit={{ opacity: 0, height: 0 }} className="overflow-hidden">
                      <button
                        onClick={() => setExpanded(prev => ({ ...prev, [m.idEvent]: !prev[m.idEvent] }))}
                        className="w-full flex items-center justify-center gap-2 py-2 rounded-xl bg-primary/10 border border-primary/20 text-primary text-xs font-semibold hover:bg-primary/20 transition-colors"
                      >
                        <TrendingUp className="w-3.5 h-3.5" />
                        {isExpanded ? "Hide Analysis" : "Show Full Analysis"}
                      </button>

                      <AnimatePresence>
                        {isExpanded && (
                          <motion.div initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }} exit={{ opacity: 0, height: 0 }} className="overflow-hidden">
                            <div className="mt-3 space-y-3">
                              {/* Analysis source */}
                              <div className="flex items-center justify-between">
                                <div className="flex items-center gap-1.5">
                                  <><Calculator className="w-3 h-3 text-success" /><span className="text-[10px] text-success font-semibold">Numerical model</span></>
                                </div>
                              </div>

                              {/* Win probability bars */}
                              <div className="space-y-1.5">
                                <ProbBar label={m.strHomeTeam} pct={state.data.homeWin} color="bg-primary" />
                                <ProbBar label="Draw" pct={state.data.draw} color="bg-foreground/30" />
                                <ProbBar label={m.strAwayTeam} pct={state.data.awayWin} color="bg-warning/70" />
                              </div>

                              {/* Expected goals */}
                              <div className="grid grid-cols-2 gap-1.5">
                                <StatChip label="xG H" value={state.data.hXg.toFixed(2)} />
                                <StatChip label="xG A" value={state.data.aXg.toFixed(2)} />
                              </div>

                              {state.data.shotHistoryUsed && (
                                <p className="text-[11px] text-muted-foreground">
                                  Expected goals include recent shots on target.
                                </p>
                              )}

                              {state.data.insight && (
                                <p className="text-[11px] text-muted-foreground leading-relaxed border-t border-foreground/6 pt-2.5">
                                  {state.data.insight}
                                </p>
                              )}

                              {/* Re-predict */}
                              <button onClick={() => runPredict(m)} className="w-full py-1.5 rounded-lg text-[10px] text-muted-foreground hover:text-foreground border border-foreground/8 hover:border-foreground/20 transition-colors flex items-center justify-center gap-1.5">
                                <RefreshCw className="w-3 h-3" /> Refresh Analysis
                              </button>
                            </div>
                          </motion.div>
                        )}
                      </AnimatePresence>
                    </motion.div>
                  )}
                </AnimatePresence>
                {leagueId === "england" && !isFinished && (
                  <MatchTeamNews
                    home={m.strHomeTeam}
                    away={m.strAwayTeam}
                    date={m.dateEvent || date}
                  />
                )}
              </GlassCard>
            </motion.div>
          );
        })}
      </div>
    </div>
  );
}

// ── Sub-components ────────────────────────────────────────────────────────────
function ProbBar({ label, pct, color }: { label: string; pct: number; color: string }) {
  return (
    <div className="flex items-center gap-2">
      <span className="text-[10px] text-muted-foreground w-[88px] truncate shrink-0">{label}</span>
      <div className="flex-1 h-1.5 bg-foreground/8 rounded-full overflow-hidden">
        <motion.div
          initial={{ width: 0 }}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 0.6, ease: "easeOut" }}
          className={cn("h-full rounded-full", color)}
        />
      </div>
      <span className="text-[10px] font-bold text-foreground w-7 text-right shrink-0">{pct}%</span>
    </div>
  );
}

function StatChip({ label, value, accent = false }: { label: string; value: string; accent?: boolean }) {
  return (
    <div className={cn(
      "flex flex-col items-center p-1.5 rounded-lg border text-center",
      accent ? "bg-success/8 border-success/20" : "bg-foreground/5 border-foreground/8"
    )}>
      <p className="text-[8px] text-muted-foreground uppercase tracking-wider mb-0.5">{label}</p>
      <p className={cn("text-xs font-bold", accent ? "text-success" : "text-foreground")}>{value}</p>
    </div>
  );
}
