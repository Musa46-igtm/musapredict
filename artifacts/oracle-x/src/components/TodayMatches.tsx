import React, { useEffect, useState } from "react";
import { GlassCard } from "@/components/ui/GlassCard";
import {
  Calendar, Clock, Zap, RefreshCw, TrendingUp, Sparkles,
  AlertCircle, Database, Search, X, Target, Calculator,
  Swords,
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

function normalizeTeam(name: string): string {
  return name
    .replace(/\s+(F\.?C\.?|A\.?F\.?C\.?|S\.?C\.?|R\.?C\.?)\.?\s*$/i, "")
    .trim();
}

// ── Types ─────────────────────────────────────────────────────────────────────
interface MatchEvent {
  idEvent: string;
  strEvent: string;
  strHomeTeam: string;
  strAwayTeam: string;
  strLeague: string;
  strTime: string;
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

interface ScoreLine {
  score: string;
  prob: number;
}

interface PredResult {
  homeWin: number;
  draw: number;
  awayWin: number;
  hXg: number;
  aXg: number;
  dc: string;
  dcProb: number;
  ov15: string;
  ov15Prob: number;
  gg: string;
  ggProb: number;
  possibleScores: ScoreLine[];
  insight: string;
  recommendation: string;
  rating?: string;
  source: "backend";
}

type CardState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "done"; data: PredResult }
  | { status: "error"; msg: string };

interface TodayMatchesProps {
  onMathPredict?: (leagueId: string, home: string, away: string) => void;
}

/**
 * Extracts the outermost JSON object from a string.
 * A regex like /\{.*?\}/ is non-greedy and stops at the FIRST closing brace,
 * which breaks on nested objects like { insights: { ... }, possibleScores: [...] }.
 * This walks characters and tracks brace depth instead.
 */
function extractJSON(raw: string): string | null {
  // Strip markdown code fences the model sometimes adds
  const s = raw.replace(/```(?:json)?\s*/gi, "").replace(/```\s*/g, "");
  const start = s.indexOf("{");
  if (start === -1) return null;
  let depth = 0;
  for (let i = start; i < s.length; i++) {
    if (s[i] === "{") depth++;
    else if (s[i] === "}") {
      depth--;
      if (depth === 0) return s.slice(start, i + 1);
    }
  }
  return null;
}

// ── Main component ────────────────────────────────────────────────────────────
export function TodayMatches({ onMathPredict }: TodayMatchesProps) {
  const [matches, setMatches] = useState<MatchEvent[] | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [fetchError, setFetchError] = useState(false);
  const [cards, setCards] = useState<Record<string, CardState>>({});
  const [expanded, setExpanded] = useState<Record<string, boolean>>({});
  const [search, setSearch] = useState("");

  const fetchMatches = async () => {
    setIsLoading(true);
    setFetchError(false);
    try {
      // TheSportsDB's eventsday endpoint is calendar-date based, while the
      // browser clock is UTC. Always request the actual Lagos calendar date;
      // using toISOString() here would request yesterday around midnight.
      const dates = [lagosDate(0)];
      const responses = await Promise.all(
        dates.map(date =>
          fetch(`https://www.thesportsdb.com/api/v1/json/3/eventsday.php?d=${date}&s=Soccer`)
            .then(response => {
              if (!response.ok) throw new Error(`Fixtures request failed: ${response.status}`);
              return response.json();
            })
        )
      );
      const unique = new Map<string, MatchEvent>();
      responses.flatMap(data => Array.isArray(data.events) ? data.events : []).forEach(event => {
        if (event?.idEvent) unique.set(event.idEvent, event);
      });
      const sorted = Array.from(unique.values()).sort((a, b) => {
        const timeA = a.strTime || "99:99:99";
        const timeB = b.strTime || "99:99:99";
        return timeA.localeCompare(timeB);
      });
      setMatches(sorted);
    } catch {
      setFetchError(true);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => { fetchMatches(); }, []);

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

      const hasMath = backendData !== null;

      let hw = hasMath ? Math.round(backendData!.hw * 100) : 0;
      let dr = hasMath ? Math.round(backendData!.dr * 100) : 0;
      let aw = hasMath ? 100 - hw - dr : 0;

      let partial: Partial<PredResult> = {};

      if (hasMath) {
        // Use the backend's final market calculation. Do not recompute DC from
        // rounded browser percentages: that created page-to-page label flips.
        const dc = backendData!.dc;
        const dcProb = Math.round(backendData!.dcProb * 100);

        // Build score lines from model topScores
        const possibleScores: ScoreLine[] =
          (backendData!.topScores || []).slice(0, 5).map((s: any) => ({
            score: `${s.home}-${s.away}`,
            prob: Math.round(s.prob * 100),
          }));

        partial = {
          dc, dcProb,
          ov15: backendData!.ov15,
          ov15Prob: Math.round(backendData!.ov15Prob * 100),
          gg: backendData!.gg,
          ggProb: Math.round(backendData!.ggProb * 100),
          hXg: backendData!.hXg,
          aXg: backendData!.aXg,
          possibleScores,
          insight: backendData!.story || "Numerical model analysis complete.",
          recommendation: backendData!.dc,
          rating: backendData!.rating,
        };
      } else {
        // Never fabricate a prediction with an uncalibrated language model when
        // the numerical engine cannot identify the fixture or fetch its data.
        throw new Error("No supported numerical prediction is available for this fixture.");
      }

      const result: PredResult = {
        homeWin: hw,
        draw: dr,
        awayWin: aw,
        hXg: partial.hXg ?? 0,
        aXg: partial.aXg ?? 0,
        dc: partial.dc ?? "Home or Draw",
        dcProb: partial.dcProb ?? hw + dr,
        ov15: partial.ov15 ?? "YES",
        ov15Prob: partial.ov15Prob ?? 60,
        gg: partial.gg ?? "YES",
        ggProb: partial.ggProb ?? 50,
        possibleScores: partial.possibleScores ?? [],
        insight: partial.insight ?? "",
        recommendation: partial.recommendation ?? "Home Win",
        rating: partial.rating,
        source: "backend",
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
  if (isLoading) {
    return (
      <div className="w-full max-w-5xl mx-auto px-4">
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

  if (fetchError) {
    return (
      <div className="w-full max-w-md mx-auto text-center py-16 px-4">
        <GlassCard className="p-8 border-destructive/20">
          <p className="text-destructive font-medium mb-4">Could not load today's fixtures.</p>
          <button onClick={fetchMatches} className="inline-flex items-center gap-2 px-5 py-2.5 bg-primary/10 hover:bg-primary/20 border border-primary/20 rounded-xl text-primary text-sm font-semibold transition-colors">
            <RefreshCw className="w-4 h-4" /> Retry
          </button>
        </GlassCard>
      </div>
    );
  }

  if (!matches || matches.length === 0) {
    return (
      <div className="w-full max-w-md mx-auto text-center py-20 px-4">
        <div className="w-16 h-16 rounded-full bg-primary/10 border border-primary/20 flex items-center justify-center mx-auto mb-4">
          <Calendar className="w-7 h-7 text-primary" />
        </div>
        <h3 className="text-lg font-bold text-foreground mb-2">No Matches Today</h3>
        <p className="text-muted-foreground text-sm">No soccer fixtures scheduled right now. Switch to Predict to analyse any match manually.</p>
      </div>
    );
  }

  // ── Render ─────────────────────────────────────────────────────────────────
  return (
    <div className="w-full max-w-6xl mx-auto px-4">
      {/* Header + search */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center gap-3 mb-4">
        <div className="flex items-center gap-2 shrink-0">
          <Calendar className="w-4 h-4 text-primary" />
          <span className="text-sm font-semibold text-foreground">Today's Fixtures</span>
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
          <Calculator className="w-3 h-3 text-emerald-400/70" />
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
                      ? <Database className="w-2.5 h-2.5 text-emerald-400/60" />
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
                        onClick={() => onMathPredict(leagueId, m.strHomeTeam, m.strAwayTeam)}
                        className="w-full flex items-center justify-center gap-2 py-2.5 rounded-xl font-bold text-sm bg-emerald-400/10 text-emerald-400 border border-emerald-400/25 hover:bg-emerald-400/20 hover:border-emerald-400/40 transition-all duration-200"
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
                              {/* Source + rating row */}
                              <div className="flex items-center justify-between">
                                <div className="flex items-center gap-1.5">
                                  <><Calculator className="w-3 h-3 text-emerald-400" /><span className="text-[10px] text-emerald-400 font-semibold">Numerical model</span></>
                                </div>
                                {state.data.rating && (
                                  <span className={cn(
                                    "text-[9px] font-black px-2 py-0.5 rounded-full border uppercase",
                                    state.data.rating === "LOCK" ? "text-emerald-400 border-emerald-400/30 bg-emerald-400/10" :
                                    state.data.rating === "GOOD" ? "text-primary border-primary/30 bg-primary/10" :
                                    state.data.rating === "RISKY" ? "text-amber-400 border-amber-400/30 bg-amber-400/10" :
                                    "text-rose-400 border-rose-400/30 bg-rose-400/10"
                                  )}>{state.data.rating}</span>
                                )}
                              </div>

                              {/* Win probability bars */}
                              <div className="space-y-1.5">
                                <ProbBar label={m.strHomeTeam} pct={state.data.homeWin} color="bg-primary" />
                                <ProbBar label="Draw" pct={state.data.draw} color="bg-foreground/30" />
                                <ProbBar label={m.strAwayTeam} pct={state.data.awayWin} color="bg-amber-400/70" />
                              </div>

                              {/* xG + market stats */}
                              <div className="grid grid-cols-4 gap-1.5">
                                <StatChip label="xG H" value={state.data.hXg.toFixed(2)} />
                                <StatChip label="xG A" value={state.data.aXg.toFixed(2)} />
                                <StatChip label="Ov 1.5" value={`${state.data.ov15Prob}%`} accent={state.data.ov15 === "YES"} />
                                <StatChip label="BTTS" value={`${state.data.ggProb}%`} accent={state.data.gg === "YES"} />
                              </div>

                              {/* Double Chance */}
                              <div className="flex items-center gap-2 p-2.5 rounded-xl bg-primary/10 border border-primary/20">
                                <Target className="w-3.5 h-3.5 text-primary shrink-0" />
                                <div className="flex-1 min-w-0">
                                  <p className="text-[9px] text-muted-foreground uppercase tracking-wider font-semibold">Double Chance</p>
                                  <p className="text-xs text-primary font-bold leading-tight truncate">{state.data.dc}</p>
                                </div>
                                <span className="text-sm font-black text-primary shrink-0">{state.data.dcProb}%</span>
                              </div>

                              {/* Possible Scores */}
                              {state.data.possibleScores.length > 0 && (
                                <div>
                                  <p className="text-[9px] text-muted-foreground uppercase tracking-wider font-semibold mb-1.5 flex items-center gap-1">
                                    <Swords className="w-2.5 h-2.5" /> Possible Scores
                                  </p>
                                  <div className="flex flex-wrap gap-1.5">
                                    {state.data.possibleScores.map((s, i) => (
                                      <div
                                        key={i}
                                        className={cn(
                                          "flex items-center gap-1.5 px-2.5 py-1 rounded-lg border text-xs font-bold transition-all",
                                          i === 0
                                            ? "bg-primary/15 border-primary/35 text-primary shadow-[0_0_10px_rgba(var(--primary),0.2)]"
                                            : "bg-foreground/5 border-foreground/10 text-foreground"
                                        )}
                                      >
                                        <span>{s.score}</span>
                                        <span className={cn(
                                          "text-[9px] font-semibold",
                                          i === 0 ? "text-primary/70" : "text-muted-foreground"
                                        )}>{s.prob}%</span>
                                      </div>
                                    ))}
                                  </div>
                                </div>
                              )}

                              {/* Best Pick */}
                              <div className="flex items-center gap-2 p-2 rounded-xl bg-foreground/5 border border-foreground/8">
                                <Zap className="w-3 h-3 text-primary/70 shrink-0" />
                                <div>
                                  <p className="text-[9px] text-muted-foreground uppercase tracking-wider font-semibold">Best Pick</p>
                                  <p className="text-xs text-foreground font-bold">{state.data.recommendation}</p>
                                </div>
                              </div>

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
      accent ? "bg-emerald-400/8 border-emerald-400/20" : "bg-foreground/5 border-foreground/8"
    )}>
      <p className="text-[8px] text-muted-foreground uppercase tracking-wider mb-0.5">{label}</p>
      <p className={cn("text-xs font-bold", accent ? "text-emerald-400" : "text-foreground")}>{value}</p>
    </div>
  );
}
