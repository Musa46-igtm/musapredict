import React, { useEffect, useRef, useState } from "react";
import { useSearch } from "wouter";
import { BrandLink } from "@/components/BrandLink";
import { ThemeToggle } from "@/components/ThemeToggle";
import { useGetLeagues, useGetTeams, usePredict } from "@workspace/api-client-react";
import { GlassCard } from "@/components/ui/GlassCard";
import { PredictionCard } from "@/components/PredictionCard";
import { motion, AnimatePresence } from "framer-motion";
import {
  ChevronRight, Globe, Loader2, RefreshCw, Swords,
  FlaskConical, Sparkles, Calendar, Target,
  Database
} from "lucide-react";
import { AiMode } from '@/components/AiMode';
import { LeagueTable } from '@/components/LeagueTable';
import { TodayMatches } from '@/components/TodayMatches';
import { cn } from "@/lib/utils";

type Mode = "normal" | "simulation";
type LeagueInfo = { id: string; name: string; flag: string };


export default function Home() {
  const [step, setStep] = useState<0 | 1 | 2>(0);
  const [mode, setMode] = useState<Mode>("normal");

  // Normal mode state
  const [selectedLeague, setSelectedLeague] = useState<LeagueInfo | null>(null);
  const [homeTeam, setHomeTeam] = useState("");
  const [awayTeam, setAwayTeam] = useState("");

  // Simulation mode state
  const [simHomeLeague, setSimHomeLeague] = useState<LeagueInfo | null>(null);
  const [simAwayLeague, setSimAwayLeague] = useState<LeagueInfo | null>(null);
  const [simHomeTeam, setSimHomeTeam] = useState("");
  const [simAwayTeam, setSimAwayTeam] = useState("");

  const search = useSearch();
  const [pageTab, setPageTab] = useState<"predict" | "today" | "table" | "ai">(() =>
    new URLSearchParams(search).get("tab") === "fixtures" ? "today" : "predict"
  );
  const [autoTriggerPredict, setAutoTriggerPredict] = useState(false);



  const { data: leaguesData, isLoading: loadingLeagues, isError: errorLeagues } = useGetLeagues();

  // Normal mode teams
  const { data: teamsData, isLoading: loadingTeams } = useGetTeams(
    { league: selectedLeague?.id || "" },
    { query: { enabled: !!selectedLeague } }
  );

  // Simulation mode — separate team lists per side
  const { data: simHomeTeamsData, isLoading: loadingSimHome } = useGetTeams(
    { league: simHomeLeague?.id || "" },
    { query: { enabled: !!simHomeLeague } }
  );
  const { data: simAwayTeamsData, isLoading: loadingSimAway } = useGetTeams(
    { league: simAwayLeague?.id || "" },
    { query: { enabled: !!simAwayLeague } }
  );

  const predictMutation = usePredict();
  const resultsTopRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (step === 2 && predictMutation.data) {
       window.scrollTo({ top: 0, left: 0, behavior: "smooth" });
      document.documentElement.scrollTop = 0;
      document.body.scrollTop = 0;
      requestAnimationFrame(() => {
        if (resultsTopRef.current) {
          resultsTopRef.current.scrollIntoView({ behavior: "smooth", block: "start" });
        }
      });
    }
  }, [step, predictMutation.data]);

  // "We Advise Math" — called from TodayMatches for supported-league fixtures.
  // Auto-fills predict form and fires the model without any manual steps.
  const handleMathPredict = (leagueId: string, home: string, away: string) => {
    const league = leaguesData?.leagues.find(l => l.id === leagueId);
    if (!league) return;
    predictMutation.reset();
    setMode('normal');
    setSelectedLeague(league);
    setHomeTeam(home);
    setAwayTeam(away);
    setStep(1); // teams-selected state; auto-trigger advances to step 2 on success
    setPageTab('predict');
    setAutoTriggerPredict(true);
  };

  // Fire prediction once all state from handleMathPredict is committed
  useEffect(() => {
    if (autoTriggerPredict && selectedLeague && homeTeam && awayTeam) {
      setAutoTriggerPredict(false);
      predictMutation.mutate(
        { data: { league: selectedLeague.id, home: homeTeam, away: awayTeam } },
        { onSuccess: () => setStep(2) }
      );
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [autoTriggerPredict, selectedLeague, homeTeam, awayTeam]);

  const handleSelectLeague = (league: LeagueInfo) => {
    setSelectedLeague(league); setHomeTeam(""); setAwayTeam(""); setStep(1);
  };

  const handlePredict = () => {
    if (!selectedLeague || !homeTeam || !awayTeam) return;
    predictMutation.mutate(
      { data: { league: selectedLeague.id, home: homeTeam, away: awayTeam } },
      { onSuccess: () => setStep(2) }
    );
  };

  const handleSimulatePredict = () => {
    if (!simHomeLeague || !simHomeTeam || !simAwayLeague || !simAwayTeam) return;
    predictMutation.mutate(
      {
        data: {
          league: simHomeLeague.id,
          home: simHomeTeam,
          away: simAwayTeam,
          homeLeague: simHomeLeague.id,
          awayLeague: simAwayLeague.id,
        },
      },
      { onSuccess: () => setStep(2) }
    );
  };

  const resetFlow = () => {
    setStep(0);
    setSelectedLeague(null);
    setHomeTeam(""); setAwayTeam("");
    setSimHomeLeague(null); setSimAwayLeague(null);
    setSimHomeTeam(""); setSimAwayTeam("");
    predictMutation.reset();
  };

  const switchMode = (m: Mode) => {
    setMode(m);
    setStep(0);
    setSelectedLeague(null); setHomeTeam(""); setAwayTeam("");
    setSimHomeLeague(null); setSimAwayLeague(null);
    setSimHomeTeam(""); setSimAwayTeam("");
    predictMutation.reset();
  };


  const simReady = !!simHomeLeague && !!simHomeTeam && !!simAwayLeague && !!simAwayTeam;
  const resultHome = mode === "simulation" ? simHomeTeam : homeTeam;
  const resultAway = mode === "simulation" ? simAwayTeam : awayTeam;

  return (
    <div className="min-h-screen bg-background">
      <header className="sticky top-0 z-30 border-b border-border bg-background/95 backdrop-blur">
        <div className="section-wrap flex min-h-17 items-center justify-between gap-3">
          <BrandLink />
          <ThemeToggle />
        </div>
      </header>
      <main className="section-wrap min-w-0 pb-16 pt-5 sm:pt-8">
        <nav aria-label="Football tools" className="mb-8 grid w-full grid-cols-4 gap-1 rounded-2xl border border-border bg-muted p-1 sm:mx-auto sm:max-w-3xl">
          {([
            { id: "predict", icon: Target, label: "Predict", short: "Predict" },
            { id: "today", icon: Calendar, label: "Fixtures", short: "Fixtures" },
            { id: "table", icon: Database, label: "League table", short: "Table" },
            { id: "ai", icon: Sparkles, label: "Musa AI", short: "AI" },
          ] as const).map(({ id, icon: Icon, label, short }) => (
            <button
              key={id}
              type="button"
              aria-pressed={pageTab === id}
              onClick={() => setPageTab(id)}
              className={cn(
                "field-tab flex min-h-12 flex-col items-center justify-center gap-1 text-xs sm:flex-row sm:gap-2 sm:text-sm",
                pageTab === id ? "bg-primary text-primary-foreground" : "text-muted-foreground hover:bg-card hover:text-foreground"
              )}
            >
              <Icon className="size-4 shrink-0" />
              <span className="sm:hidden">{short}</span>
              <span className="hidden sm:inline">{label}</span>
            </button>
          ))}
        </nav>

        <AnimatePresence mode="wait">
          {pageTab === 'today' && (
            <motion.div key="today" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -10 }}>
              <TodayMatches onMathPredict={handleMathPredict} />
            </motion.div>
          )}
          {pageTab === 'ai' && (
            <motion.div key="ai" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -10 }}>
              <AiMode />
            </motion.div>
          )}
          {pageTab === 'table' && (
            <motion.div key="table" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -10 }}>
              <LeagueTable leagueId={selectedLeague?.id || 'england'} leagueName={selectedLeague?.name || 'Premier League'} />
            </motion.div>
          )}
        </AnimatePresence>

        <div className={cn("flex-1 flex flex-col", pageTab !== 'predict' && 'hidden')}>
        {/* Header + Mode Toggle — shown on steps 0 and 1 */}
        {step !== 2 && (
          <div className="text-center mb-8">
            <motion.h1
              initial={{ opacity: 0, y: -10 }}
              animate={{ opacity: 1, y: 0 }}
              className="text-3xl sm:text-4xl font-display font-black text-foreground mb-4"
            >
              Match <span className="text-primary">Predictor</span>
            </motion.h1>

            {/* Mode toggle tabs */}
            <div className="inline-flex items-center bg-foreground/5 border border-border rounded-2xl p-1 gap-1">
              <button
                onClick={() => switchMode("normal")}
                className={cn(
                  "flex min-h-11 items-center gap-2 px-3 sm:px-4 rounded-xl text-sm font-semibold transition-all duration-200",
                  mode === "normal"
                    ? "bg-primary text-primary-foreground shadow-sm"
                    : "text-muted-foreground hover:text-foreground"
                )}
              >
                <Globe className="w-3.5 h-3.5" />
                League Match
              </button>
              <button
                onClick={() => switchMode("simulation")}
                className={cn(
                  "flex min-h-11 items-center gap-2 px-3 sm:px-4 rounded-xl text-sm font-semibold transition-all duration-200",
                  mode === "simulation"
                    ? "bg-primary text-primary-foreground shadow-sm"
                    : "text-muted-foreground hover:text-foreground"
                )}
              >
                <FlaskConical className="w-3.5 h-3.5" />
                Simulation
              </button>
            </div>

            <p className="text-muted-foreground text-xs font-medium mt-3">
              {mode === "normal"
                ? "Select a league to begin your analysis"
                : "Pick teams from any league for a cross-league matchup"}
            </p>
          </div>
        )}

        {/* Content */}
        <div className="flex-1 flex flex-col">
          <AnimatePresence mode="wait">

            {/* ── NORMAL MODE: STEP 0 — LEAGUE ── */}
            {step === 0 && mode === "normal" && (
              <motion.div
                key="step0-normal"
                initial={{ opacity: 0, scale: 0.97 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, y: -16 }}
                transition={{ duration: 0.25 }}
                className="w-full max-w-5xl mx-auto"
              >
                {loadingLeagues ? (
                  <div className="flex items-center justify-center py-24">
                    <Loader2 className="w-8 h-8 text-primary animate-spin" />
                  </div>
                ) : errorLeagues ? (
                  <div className="text-center py-24 text-destructive text-sm">Failed to load leagues. Is the API server running?</div>
                ) : (
                  <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-2.5 sm:gap-4">
                    {leaguesData?.leagues.map((league) => (
                      <button
                        key={league.id}
                        type="button"
                        onClick={() => handleSelectLeague(league)}
                        className="flex min-h-28 flex-col items-start justify-between gap-3 rounded-2xl border border-border bg-card p-3.5 text-left shadow-sm transition-colors hover:border-primary/40 hover:bg-muted sm:min-h-36 sm:p-5"
                      >
                        <span className="text-2xl sm:text-3xl">{league.flag}</span>
                        <div>
                          <p className="font-semibold text-foreground text-sm sm:text-base leading-tight">{league.name}</p>
                          <p className="text-[10px] sm:text-xs text-muted-foreground uppercase tracking-widest mt-0.5">{league.country}</p>
                        </div>
                      </button>
                    ))}
                  </div>
                )}
              </motion.div>
            )}

            {/* ── NORMAL MODE: STEP 1 — TEAMS ── */}
            {step === 1 && mode === "normal" && selectedLeague && (
              <motion.div
                key="step1-normal"
                initial={{ opacity: 0, x: 16 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -16 }}
                transition={{ duration: 0.25 }}
                className="w-full max-w-4xl mx-auto"
              >
                <div className="mb-6 flex items-center gap-4">
                  <button
                    onClick={() => setStep(0)}
                    className="flex items-center gap-1.5 text-muted-foreground hover:text-primary text-sm font-medium transition-colors"
                  >
                    <ChevronRight className="w-4 h-4 rotate-180" /> Back
                  </button>
                  <div className="flex items-center gap-2.5">
                    <span className="text-2xl">{selectedLeague.flag}</span>
                    <h2 className="text-xl font-bold text-foreground">{selectedLeague.name}</h2>
                  </div>
                </div>

                {loadingTeams ? (
                  <div className="flex items-center justify-center py-24">
                    <Loader2 className="w-8 h-8 text-primary animate-spin" />
                  </div>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-5 relative">
                    <div className="hidden md:flex absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-11 h-11 bg-card rounded-full border border-border items-center justify-center z-10 shadow-xl">
                      <Swords className="w-4 h-4 text-muted-foreground" />
                    </div>

                    {/* Home */}
                    <GlassCard className="p-5 border-t-2 border-t-primary">
                      <div className="flex items-center justify-between mb-4">
                        <div>
                          <p className="text-[10px] text-muted-foreground uppercase tracking-widest font-medium mb-0.5">Home Side</p>
                          <h3 className="text-primary text-base font-bold">{homeTeam || "Select team"}</h3>
                        </div>
                        {homeTeam && <span className="text-[10px] px-2 py-1 bg-primary/15 text-primary rounded-lg border border-primary/25 font-semibold">✓ SET</span>}
                      </div>
                      <div className="space-y-1 max-h-[350px] overflow-y-auto pr-1 custom-scrollbar">
                        {teamsData?.teams.map(t => (
                          <button
                            key={`h-${t}`}
                            onClick={() => setHomeTeam(t)}
                            disabled={t === awayTeam}
                            className={cn(
                              "w-full text-left px-3.5 py-2.5 rounded-lg transition-all duration-100 text-sm font-semibold",
                              homeTeam === t
                                ? "bg-primary/20 text-primary border border-primary/40"
                                : t === awayTeam
                                  ? "opacity-20 cursor-not-allowed text-muted-foreground"
                                  : "text-foreground/75 hover:bg-foreground/6 hover:text-foreground"
                            )}
                          >{t}</button>
                        ))}
                      </div>
                    </GlassCard>

                    {/* Away */}
                    <GlassCard className="p-5 border-t-2 border-t-amber-500">
                      <div className="flex items-center justify-between mb-4">
                        <div>
                          <p className="text-[10px] text-muted-foreground uppercase tracking-widest font-medium mb-0.5">Away Side</p>
                          <h3 className="text-warning text-base font-bold">{awayTeam || "Select team"}</h3>
                        </div>
                        {awayTeam && <span className="text-[10px] px-2 py-1 bg-warning/15 text-warning rounded-lg border border-warning/25 font-semibold">✓ SET</span>}
                      </div>
                      <div className="space-y-1 max-h-[350px] overflow-y-auto pr-1 custom-scrollbar">
                        {teamsData?.teams.map(t => (
                          <button
                            key={`a-${t}`}
                            onClick={() => setAwayTeam(t)}
                            disabled={t === homeTeam}
                            className={cn(
                              "w-full text-left px-3.5 py-2.5 rounded-lg transition-all duration-100 text-sm font-semibold",
                              awayTeam === t
                                ? "bg-warning/20 text-warning border border-warning/40"
                                : t === homeTeam
                                  ? "opacity-20 cursor-not-allowed text-muted-foreground"
                                  : "text-foreground/75 hover:bg-foreground/6 hover:text-foreground"
                            )}
                          >{t}</button>
                        ))}
                      </div>
                    </GlassCard>
                  </div>
                )}

                <div className="mt-8 flex justify-center">
                  <button
                    onClick={handlePredict}
                    disabled={!homeTeam || !awayTeam || predictMutation.isPending}
                    className="group relative w-full sm:w-auto px-5 sm:px-10 py-4 bg-primary text-primary-foreground font-bold text-sm rounded-xl overflow-hidden disabled:opacity-35 disabled:cursor-not-allowed shadow-sm hover:brightness-110 transition-all duration-300 tracking-wide"
                  >
                    <div className="absolute inset-0 bg-gradient-to-r from-transparent via-white/15 to-transparent -translate-x-full group-hover:translate-x-full transition-transform duration-700" />
                    <span className="relative z-10 flex items-center justify-center gap-2">
                      {predictMutation.isPending
                        ? <><Loader2 className="w-4 h-4 animate-spin" /> Analyzing…</>
                        : <><Target className="w-4 h-4" /> Run prediction</>}
                    </span>
                  </button>
                </div>

                {predictMutation.isPending && <ScanLine />}
                {predictMutation.isError && <ErrorBanner error={predictMutation.error} />}
              </motion.div>
            )}

            {/* ── SIMULATION MODE: STEP 0 — TEAM PICKER ── */}
            {step === 0 && mode === "simulation" && (
              <motion.div
                key="step0-sim"
                initial={{ opacity: 0, scale: 0.97 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, y: -16 }}
                transition={{ duration: 0.25 }}
                className="w-full max-w-5xl mx-auto"
              >
                {loadingLeagues ? (
                  <div className="flex items-center justify-center py-24">
                    <Loader2 className="w-8 h-8 text-primary animate-spin" />
                  </div>
                ) : (
                  <>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-5 relative">
                      {/* VS badge */}
                      <div className="hidden md:flex absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-11 h-11 bg-card rounded-full border border-border items-center justify-center z-10 shadow-xl">
                        <Swords className="w-4 h-4 text-muted-foreground" />
                      </div>

                      {/* HOME SIDE */}
                      <SimTeamCard
                        side="home"
                        leagues={leaguesData?.leagues || []}
                        selectedLeague={simHomeLeague}
                        onSelectLeague={(lg) => { setSimHomeLeague(lg); setSimHomeTeam(""); }}
                        teams={simHomeTeamsData?.teams || []}
                        loadingTeams={loadingSimHome}
                        selectedTeam={simHomeTeam}
                        onSelectTeam={setSimHomeTeam}
                        disabledTeam={simHomeLeague?.id === simAwayLeague?.id ? simAwayTeam : ""}
                      />

                      {/* AWAY SIDE */}
                      <SimTeamCard
                        side="away"
                        leagues={leaguesData?.leagues || []}
                        selectedLeague={simAwayLeague}
                        onSelectLeague={(lg) => { setSimAwayLeague(lg); setSimAwayTeam(""); }}
                        teams={simAwayTeamsData?.teams || []}
                        loadingTeams={loadingSimAway}
                        selectedTeam={simAwayTeam}
                        onSelectTeam={setSimAwayTeam}
                        disabledTeam={simHomeLeague?.id === simAwayLeague?.id ? simHomeTeam : ""}
                      />
                    </div>

                    <div className="mt-8 flex flex-col items-center gap-4">
                      <button
                        onClick={handleSimulatePredict}
                        disabled={!simReady || predictMutation.isPending}
                        className="group relative w-full sm:w-auto px-5 sm:px-10 py-4 bg-primary text-primary-foreground font-bold text-sm rounded-xl overflow-hidden disabled:opacity-35 disabled:cursor-not-allowed shadow-sm hover:brightness-110 transition-all duration-300 tracking-wide"
                      >
                        <div className="absolute inset-0 bg-gradient-to-r from-transparent via-white/15 to-transparent -translate-x-full group-hover:translate-x-full transition-transform duration-700" />
                        <span className="relative z-10 flex items-center justify-center gap-2">
                          {predictMutation.isPending
                            ? <><Loader2 className="w-4 h-4 animate-spin" /> Simulating...</>
                            : <><FlaskConical size={18} /> Run Simulation</>}
                        </span>
                      </button>

                      {simReady && (
                        <p className="text-muted-foreground text-xs text-center">
                          {simHomeTeam} ({simHomeLeague?.name}) vs {simAwayTeam} ({simAwayLeague?.name})
                        </p>
                      )}
                    </div>

                    {predictMutation.isPending && <ScanLine />}
                    {predictMutation.isError && <ErrorBanner error={predictMutation.error} />}
                  </>
                )}
              </motion.div>
            )}

            {/* ── STEP 2: RESULTS ── */}
            {step === 2 && predictMutation.data && (
              <motion.div
                key="step2"
                ref={resultsTopRef}
                initial={{ opacity: 0, scale: 0.97 }}
                animate={{ opacity: 1, scale: 1 }}
                transition={{ duration: 0.4, ease: "easeOut" }}
                className="w-full scroll-mt-4"
              >
                <PredictionCard
                  data={predictMutation.data}
                  homeName={resultHome}
                  awayName={resultAway}
                />

                <div className="mt-10 flex justify-center">
                  <button
                    onClick={resetFlow}
                    className="flex items-center gap-2 px-6 py-3 bg-foreground/5 hover:bg-foreground/8 text-foreground rounded-xl border border-border transition-colors font-medium text-sm"
                  >
                    <RefreshCw className="w-4 h-4" /> Analyze Another Match
                  </button>
                </div>
              </motion.div>
            )}

          </AnimatePresence>
        </div>
        </div>
      </main>
    </div>
  );
}

// ── Sub-components ─────────────────────────────────────────────────────────────

function ScanLine() {
  return (
    <div className="fixed inset-0 z-50 pointer-events-none overflow-hidden">
      <div
        className={cn(
          "w-full h-0.5 absolute top-0 left-0 animate-[scan_2s_linear_infinite]",
          "bg-primary/75"
        )}
      />
    </div>
  );
}

function ErrorBanner({ error }: { error: unknown }) {
  return (
    <div className="mt-5 text-center text-destructive bg-destructive/10 py-3 px-6 rounded-xl border border-destructive/20 text-sm">
      {error instanceof Error ? error.message : "Match analysis is temporarily unavailable."}
    </div>
  );
}

interface SimTeamCardProps {
  side: "home" | "away";
  leagues: Array<{ id: string; name: string; flag: string }>;
  selectedLeague: { id: string; name: string; flag: string } | null;
  onSelectLeague: (lg: { id: string; name: string; flag: string }) => void;
  teams: string[];
  loadingTeams: boolean;
  selectedTeam: string;
  onSelectTeam: (t: string) => void;
  disabledTeam: string;
}

function SimTeamCard({
  side, leagues, selectedLeague, onSelectLeague,
  teams, loadingTeams, selectedTeam, onSelectTeam, disabledTeam,
}: SimTeamCardProps) {
  const isHome = side === "home";
  const accentBorder = isHome ? "border-t-primary" : "border-t-violet-500";
  const accentText   = isHome ? "text-primary" : "text-primary";
  const accentBadge  = isHome
    ? "bg-primary/15 text-primary border-primary/25"
    : "bg-primary/15 text-primary border-primary/25";
  const activeTeam   = isHome
    ? "bg-primary/20 text-primary border border-primary/40"
    : "bg-primary/20 text-primary border border-primary/40";
  const activeLeague = isHome
    ? "bg-primary/20 text-primary border-primary/40"
    : "bg-primary/20 text-primary border-primary/40";

  return (
    <GlassCard className={cn("p-5 border-t-2", accentBorder)}>
      {/* Header */}
      <div className="flex items-center justify-between mb-3">
        <div>
          <p className="text-[10px] text-muted-foreground uppercase tracking-widest font-medium mb-0.5">
            {isHome ? "Home Side" : "Away Side"}
          </p>
          <h3 className={cn("text-base font-bold", accentText)}>
            {selectedTeam || "Select team"}
          </h3>
        </div>
        {selectedTeam && (
          <span className={cn("text-[10px] px-2 py-1 rounded-lg border font-semibold", accentBadge)}>✓ SET</span>
        )}
      </div>

      {/* League picker — compact scrollable row */}
      <div className="mb-3">
        <p className="text-[10px] text-muted-foreground uppercase tracking-widest font-medium mb-2">League</p>
        <div className="flex flex-wrap gap-1.5">
          {leagues.map(lg => (
            <button
              key={lg.id}
              onClick={() => onSelectLeague(lg)}
              title={lg.name}
              className={cn(
                "flex items-center gap-1 px-2 py-1 rounded-lg text-xs font-semibold border transition-all duration-150",
                selectedLeague?.id === lg.id
                  ? activeLeague
                  : "text-muted-foreground border-border hover:border-border hover:text-foreground"
              )}
            >
              <span className="text-sm leading-none">{lg.flag}</span>
              <span className="hidden sm:block">{lg.name}</span>
            </button>
          ))}
        </div>
      </div>

      {/* Team list */}
      <div className="min-h-[140px]">
        {!selectedLeague ? (
          <div className="flex items-center justify-center h-28 text-muted-foreground text-xs">
            Pick a league above
          </div>
        ) : loadingTeams ? (
          <div className="flex items-center justify-center h-28">
            <Loader2 className="w-5 h-5 text-muted-foreground animate-spin" />
          </div>
        ) : (
          <div className="space-y-1 max-h-[260px] overflow-y-auto pr-1 custom-scrollbar">
            {teams.map(t => (
              <button
                key={t}
                onClick={() => onSelectTeam(t)}
                disabled={t === disabledTeam}
                className={cn(
                  "w-full text-left px-3.5 py-2.5 rounded-lg transition-all duration-100 text-sm font-semibold",
                  selectedTeam === t
                    ? activeTeam
                    : t === disabledTeam
                      ? "opacity-20 cursor-not-allowed text-muted-foreground"
                      : "text-foreground/75 hover:bg-foreground/6 hover:text-foreground"
                )}
              >{t}</button>
            ))}
          </div>
        )}
      </div>
    </GlassCard>
  );
}
