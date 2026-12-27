import React, { useEffect, useRef, useState } from "react";
import { Link } from "wouter";
import { useGetLeagues, useGetTeams, usePredict } from "@workspace/api-client-react";
import { GlassCard } from "@/components/ui/GlassCard";
import { PredictionCard } from "@/components/PredictionCard";
import { motion, AnimatePresence } from "framer-motion";
import {
  ChevronRight, Globe, Loader2, RefreshCw, Swords,
  TrendingUp, LogOut, User, ChevronDown, FlaskConical, Sparkles, Calendar, Target, Moon, Sun,
  Database
} from "lucide-react";
import { AiMode } from '@/components/AiMode';
import { LeagueTable } from '@/components/LeagueTable';
import { TodayMatches } from '@/components/TodayMatches';
import { useTheme } from '@/context/ThemeContext';
import { cn } from "@/lib/utils";
import { useAuth } from "@/context/AuthContext";
import { usePickCard } from "@/context/PickCardContext";
import { OracleLogoIcon } from "@/components/OracleLogo";

type Mode = "normal" | "simulation";
type LeagueInfo = { id: string; name: string; flag: string };

const BG_IMAGE_URL = `${import.meta.env.BASE_URL}images/bg-stadium.png`;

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

  const [menuOpen, setMenuOpen] = useState(false);
  const [pageTab, setPageTab] = useState<'predict' | 'today' | 'table' | 'ai'>('predict');
  const [autoTriggerPredict, setAutoTriggerPredict] = useState(false);

  const { theme, toggle } = useTheme();
  const { user, logout } = useAuth();
  const { picks, openCard } = usePickCard();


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

  const displayName = user?.firstName || user?.email?.split("@")[0] || "Guest";
  const initials = displayName.slice(0, 2).toUpperCase();

  const simReady = !!simHomeLeague && !!simHomeTeam && !!simAwayLeague && !!simAwayTeam;
  const resultLeague = mode === "simulation"
    ? (simHomeLeague?.id || "simulation")
    : (selectedLeague?.id || "");
  const resultHome = mode === "simulation" ? simHomeTeam : homeTeam;
  const resultAway = mode === "simulation" ? simAwayTeam : awayTeam;

  return (
    <main className="min-h-screen relative overflow-x-hidden flex flex-col pb-24">
      {/* Background */}
      <div className="fixed inset-0 z-0 pointer-events-none">
        <img src={BG_IMAGE_URL} alt="" className="w-full h-full object-cover opacity-20" />
        <div className="absolute inset-0 bg-gradient-to-b from-background via-background/85 to-background" />
        <div className="absolute inset-0 bg-[linear-gradient(to_right,#ffffff08_1px,transparent_1px),linear-gradient(to_bottom,#ffffff08_1px,transparent_1px)] bg-[size:32px_32px] [mask-image:radial-gradient(ellipse_60%_50%_at_50%_0%,#000_70%,transparent_100%)]" />
      </div>

      {/* Navbar */}
      <nav className="relative z-20 w-full border-b border-white/6 bg-background/60 backdrop-blur-xl">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 flex items-center justify-between h-16">
          <div className="flex items-center gap-3">
            <Link href="/" className="flex items-center gap-3 group">
              <div className="flex items-center justify-center w-9 h-9 rounded-xl bg-gradient-to-br from-primary/25 to-primary/5 border border-primary/20 shadow-[0_0_20px_rgba(6,182,212,0.2)] group-hover:shadow-[0_0_28px_rgba(6,182,212,0.38)] transition-shadow">
                <OracleLogoIcon size={20} />
              </div>
              <span className="text-xl font-display font-black tracking-tight text-white hidden sm:block group-hover:text-primary transition-colors">
                MUSA <span className="text-primary">PREDICT</span>
              </span>
            </Link>
            <Link
              href="/"
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/6 text-xs font-semibold transition-all border border-transparent hover:border-white/10 sm:ml-1"
            >
              <ChevronRight className="w-3 h-3 rotate-180" />
              Home
            </Link>
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={toggle}
              className="p-2 rounded-xl text-slate-400 hover:text-white hover:bg-white/5 transition-colors"
            >
              {theme === 'cream' ? <Moon className="w-4 h-4" /> : <Sun className="w-4 h-4" />}
            </button>
            <button
              onClick={openCard}
              className="relative flex items-center gap-2 px-4 py-2 bg-white/5 hover:bg-white/8 border border-white/10 rounded-xl text-sm font-semibold text-white transition-colors"
            >
              <TrendingUp className="w-4 h-4 text-primary" />
              <span className="hidden sm:block">Pick Card</span>
              {picks.length > 0 && (
                <span className="absolute -top-1.5 -right-1.5 w-5 h-5 bg-primary text-primary-foreground text-[10px] font-bold rounded-full flex items-center justify-center">
                  {picks.length}
                </span>
              )}
            </button>

            <div className="relative">
              <button
                onClick={() => setMenuOpen(v => !v)}
                className="flex items-center gap-2 px-3 py-2 rounded-xl hover:bg-white/6 transition-colors"
              >
                <div className="w-8 h-8 rounded-full bg-gradient-to-br from-primary/30 to-primary/10 border border-primary/30 flex items-center justify-center text-primary font-bold text-xs">
                  {user?.profileImageUrl
                    ? <img src={user.profileImageUrl} alt="" className="w-full h-full rounded-full object-cover" />
                    : initials}
                </div>
                <span className="hidden sm:block text-slate-300 text-sm font-medium max-w-[100px] truncate">{displayName}</span>
                <ChevronDown className="w-3.5 h-3.5 text-slate-500" />
              </button>

              <AnimatePresence>
                {menuOpen && (
                  <motion.div
                    initial={{ opacity: 0, scale: 0.95, y: -5 }}
                    animate={{ opacity: 1, scale: 1, y: 0 }}
                    exit={{ opacity: 0, scale: 0.95, y: -5 }}
                    transition={{ duration: 0.15 }}
                     className="absolute right-0 top-full mt-2 w-52 bg-[#211e1a] border border-primary/20 rounded-2xl shadow-2xl overflow-hidden z-50"
                  >
                    <div className="px-4 py-3 border-b border-white/8">
                      <p className="text-white font-semibold text-sm truncate">{displayName}</p>
                      <p className="text-slate-500 text-xs truncate">No account required</p>
                    </div>
                    <div className="p-1.5">
                      <button
                        onClick={() => { logout(); setMenuOpen(false); }}
                        className="flex items-center gap-2.5 w-full px-3 py-2.5 text-sm text-slate-300 hover:text-rose-400 hover:bg-rose-500/10 rounded-xl transition-colors"
                      >
                        <LogOut className="w-4 h-4" /> Sign Out
                      </button>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          </div>
        </div>
      </nav>

      <div className="relative z-10 w-full max-w-7xl mx-auto flex-1 flex flex-col px-4 sm:px-6 pt-10">

        {/* Tab Bar — horizontally scrollable on mobile so no tab is ever clipped */}
        <div className="w-full mb-8 flex justify-center">
          <div className="overflow-x-auto [&::-webkit-scrollbar]:hidden [-ms-overflow-style:none] [scrollbar-width:none] max-w-full">
            <div className="inline-flex items-center bg-white/5 border border-white/8 rounded-2xl p-1 gap-0.5 relative min-w-max">
              {(
                [
                  { id: 'predict',  icon: Target,    label: 'Predict',        short: 'Predict'  },
                  { id: 'today',    icon: Calendar,  label: "Today's Matches", short: 'Today'   },
                  { id: 'table',    icon: Database,  label: 'League Table',    short: 'Table'   },
                  { id: 'ai',       icon: Sparkles,  label: 'AI Mode',        short: 'AI'       },
                ] as const
              ).map(({ id, icon: Icon, label, short }) => (
                <button
                  key={id}
                  onClick={() => setPageTab(id)}
                  className={cn(
                    "relative flex items-center gap-1.5 px-3 sm:px-5 py-2 sm:py-2.5 rounded-xl text-xs sm:text-sm font-semibold transition-all duration-200 z-10 whitespace-nowrap",
                    pageTab === id ? "text-primary-foreground" : "text-slate-400 hover:text-white"
                  )}
                >
                  {pageTab === id && (
                    <motion.div layoutId="activeTab" className="absolute inset-0 bg-primary rounded-xl -z-10 shadow-[0_0_16px_rgba(var(--primary),0.4)]" />
                  )}
                  <Icon className="w-3.5 h-3.5 sm:w-4 sm:h-4 shrink-0" />
                  <span className="sm:hidden">{short}</span>
                  <span className="hidden sm:inline">{label}</span>
                </button>
              ))}
            </div>
          </div>
        </div>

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
            <motion.h2
              initial={{ opacity: 0, y: -10 }}
              animate={{ opacity: 1, y: 0 }}
              className="text-3xl sm:text-4xl font-display font-black text-white mb-4"
            >
              Match <span className="text-primary">Predictor</span>
            </motion.h2>

            {/* Mode toggle tabs */}
            <div className="inline-flex items-center bg-white/5 border border-white/8 rounded-2xl p-1 gap-1">
              <button
                onClick={() => switchMode("normal")}
                className={cn(
                  "flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold transition-all duration-200",
                  mode === "normal"
                    ? "bg-primary text-primary-foreground shadow-[0_0_16px_rgba(6,182,212,0.4)]"
                    : "text-slate-400 hover:text-white"
                )}
              >
                <Globe className="w-3.5 h-3.5" />
                League Match
              </button>
              <button
                onClick={() => switchMode("simulation")}
                className={cn(
                  "flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold transition-all duration-200",
                  mode === "simulation"
                    ? "bg-violet-600 text-white shadow-[0_0_16px_rgba(124,58,237,0.4)]"
                    : "text-slate-400 hover:text-white"
                )}
              >
                <FlaskConical className="w-3.5 h-3.5" />
                Simulation
              </button>
            </div>

            <p className="text-slate-500 text-xs font-medium mt-3">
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
                  <div className="text-center py-24 text-rose-400 text-sm">Failed to load leagues. Is the API server running?</div>
                ) : (
                  <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-3 sm:gap-4">
                    {leaguesData?.leagues.map((league) => (
                      <GlassCard
                        key={league.id}
                        interactive
                        onClick={() => handleSelectLeague(league)}
                        className="p-4 sm:p-5 flex flex-col items-center justify-center gap-3 text-center group cursor-pointer"
                      >
                        <span className="text-3xl sm:text-4xl group-hover:scale-110 transition-transform duration-200">{league.flag}</span>
                        <div>
                          <p className="font-semibold text-white text-sm sm:text-base leading-tight">{league.name}</p>
                          <p className="text-[10px] sm:text-xs text-slate-600 uppercase tracking-widest mt-0.5">{league.country}</p>
                        </div>
                      </GlassCard>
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
                    className="flex items-center gap-1.5 text-slate-500 hover:text-primary text-sm font-medium transition-colors"
                  >
                    <ChevronRight className="w-4 h-4 rotate-180" /> Back
                  </button>
                  <div className="flex items-center gap-2.5">
                    <span className="text-2xl">{selectedLeague.flag}</span>
                    <h2 className="text-xl font-bold text-white">{selectedLeague.name}</h2>
                  </div>
                </div>

                {loadingTeams ? (
                  <div className="flex items-center justify-center py-24">
                    <Loader2 className="w-8 h-8 text-primary animate-spin" />
                  </div>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-5 relative">
                    <div className="hidden md:flex absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-11 h-11 bg-card rounded-full border border-white/10 items-center justify-center z-10 shadow-xl">
                      <Swords className="w-4 h-4 text-slate-500" />
                    </div>

                    {/* Home */}
                    <GlassCard className="p-5 border-t-2 border-t-primary">
                      <div className="flex items-center justify-between mb-4">
                        <div>
                          <p className="text-[10px] text-slate-600 uppercase tracking-widest font-medium mb-0.5">Home Side</p>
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
                                  ? "opacity-20 cursor-not-allowed text-slate-500"
                                  : "text-white/75 hover:bg-white/6 hover:text-white"
                            )}
                          >{t}</button>
                        ))}
                      </div>
                    </GlassCard>

                    {/* Away */}
                    <GlassCard className="p-5 border-t-2 border-t-amber-500">
                      <div className="flex items-center justify-between mb-4">
                        <div>
                          <p className="text-[10px] text-slate-600 uppercase tracking-widest font-medium mb-0.5">Away Side</p>
                          <h3 className="text-amber-400 text-base font-bold">{awayTeam || "Select team"}</h3>
                        </div>
                        {awayTeam && <span className="text-[10px] px-2 py-1 bg-amber-500/15 text-amber-400 rounded-lg border border-amber-500/25 font-semibold">✓ SET</span>}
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
                                ? "bg-amber-500/20 text-amber-400 border border-amber-500/40"
                                : t === homeTeam
                                  ? "opacity-20 cursor-not-allowed text-slate-500"
                                  : "text-white/75 hover:bg-white/6 hover:text-white"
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
                    className="group relative px-10 py-4 bg-primary text-primary-foreground font-bold text-sm rounded-xl overflow-hidden disabled:opacity-35 disabled:cursor-not-allowed shadow-[0_0_28px_-5px_rgba(6,182,212,0.6)] hover:shadow-[0_0_40px_-2px_rgba(6,182,212,0.8)] hover:brightness-110 transition-all duration-300 tracking-wide"
                  >
                    <div className="absolute inset-0 bg-gradient-to-r from-transparent via-white/15 to-transparent -translate-x-full group-hover:translate-x-full transition-transform duration-700" />
                    <span className="relative z-10 flex items-center gap-3">
                      {predictMutation.isPending
                        ? <><Loader2 className="w-4 h-4 animate-spin" /> Analyzing...</>
                        : <><OracleLogoIcon size={18} /> Run Prediction Engine</>}
                    </span>
                  </button>
                </div>

                {predictMutation.isPending && <ScanLine />}
                {predictMutation.isError && <ErrorBanner />}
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
                    <Loader2 className="w-8 h-8 text-violet-400 animate-spin" />
                  </div>
                ) : (
                  <>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-5 relative">
                      {/* VS badge */}
                      <div className="hidden md:flex absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-11 h-11 bg-card rounded-full border border-white/10 items-center justify-center z-10 shadow-xl">
                        <Swords className="w-4 h-4 text-slate-500" />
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
                        className="group relative px-10 py-4 bg-violet-600 text-white font-bold text-sm rounded-xl overflow-hidden disabled:opacity-35 disabled:cursor-not-allowed shadow-[0_0_28px_-5px_rgba(124,58,237,0.6)] hover:shadow-[0_0_40px_-2px_rgba(124,58,237,0.8)] hover:brightness-110 transition-all duration-300 tracking-wide"
                      >
                        <div className="absolute inset-0 bg-gradient-to-r from-transparent via-white/15 to-transparent -translate-x-full group-hover:translate-x-full transition-transform duration-700" />
                        <span className="relative z-10 flex items-center gap-3">
                          {predictMutation.isPending
                            ? <><Loader2 className="w-4 h-4 animate-spin" /> Simulating...</>
                            : <><FlaskConical size={18} /> Run Simulation</>}
                        </span>
                      </button>

                      {simReady && (
                        <p className="text-slate-500 text-xs text-center">
                          {simHomeTeam} ({simHomeLeague?.name}) vs {simAwayTeam} ({simAwayLeague?.name})
                        </p>
                      )}
                    </div>

                    {predictMutation.isPending && <ScanLine color="violet" />}
                    {predictMutation.isError && <ErrorBanner />}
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
                  league={resultLeague}
                />

                {/* Account CTA Banner (Hidden when logged in) */}
                {!user && (
                  <div className="mt-8 p-6 rounded-2xl bg-gradient-to-r from-primary/10 via-slate-900 to-violet-500/10 border border-white/10 text-center">
                    <h3 className="text-lg font-bold text-white">Ready to predict?</h3>
                    <p className="text-xs text-slate-400 mt-1">
                      Create a free account and get instant access to the full prediction engine.
                    </p>
                    <div className="mt-4 flex justify-center gap-3">
                      <Link href="/auth" className="px-5 py-2.5 bg-primary text-primary-foreground font-semibold text-xs rounded-xl hover:brightness-110 transition-all">
                        Create Free Account
                      </Link>
                    </div>
                  </div>
                )}

                <div className="mt-10 flex justify-center">
                  <button
                    onClick={resetFlow}
                    className="flex items-center gap-2 px-6 py-3 bg-white/5 hover:bg-white/8 text-white rounded-xl border border-white/8 transition-colors font-medium text-sm"
                  >
                    <RefreshCw className="w-4 h-4" /> Analyze Another Match
                  </button>
                </div>
              </motion.div>
            )}

          </AnimatePresence>
        </div>
        </div>
      </div>

      {menuOpen && <div className="fixed inset-0 z-30" onClick={() => setMenuOpen(false)} />}

      <style>{`
        .custom-scrollbar::-webkit-scrollbar { width: 4px; }
        .custom-scrollbar::-webkit-scrollbar-track { background: rgba(255,255,255,0.02); border-radius: 8px; }
        .custom-scrollbar::-webkit-scrollbar-thumb { background: rgba(255,255,255,0.08); border-radius: 8px; }
        .custom-scrollbar::-webkit-scrollbar-thumb:hover { background: rgba(255,255,255,0.15); }
      `}</style>
    </main>
  );
}

// ── Sub-components ─────────────────────────────────────────────────────────────

function ScanLine({ color = "cyan" }: { color?: "cyan" | "violet" }) {
  return (
    <div className="fixed inset-0 z-50 pointer-events-none overflow-hidden">
      <div
        className={cn(
          "w-full h-0.5 absolute top-0 left-0 animate-[scan_2s_linear_infinite]",
          color === "violet"
            ? "bg-violet-500/80 shadow-[0_0_16px_4px_rgba(124,58,237,0.5)]"
            : "bg-primary/80 shadow-[0_0_16px_4px_rgba(6,182,212,0.5)]"
        )}
      />
    </div>
  );
}

function ErrorBanner() {
  return (
    <div className="mt-5 text-center text-rose-400 bg-rose-500/10 py-3 px-6 rounded-xl border border-rose-500/20 text-sm">
      Failed to run prediction. Check server connection.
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
  const accentText   = isHome ? "text-primary" : "text-violet-400";
  const accentBadge  = isHome
    ? "bg-primary/15 text-primary border-primary/25"
    : "bg-violet-500/15 text-violet-400 border-violet-500/25";
  const activeTeam   = isHome
    ? "bg-primary/20 text-primary border border-primary/40"
    : "bg-violet-500/20 text-violet-400 border border-violet-500/40";
  const activeLeague = isHome
    ? "bg-primary/20 text-primary border-primary/40"
    : "bg-violet-500/20 text-violet-400 border-violet-500/40";

  return (
    <GlassCard className={cn("p-5 border-t-2", accentBorder)}>
      {/* Header */}
      <div className="flex items-center justify-between mb-3">
        <div>
          <p className="text-[10px] text-slate-600 uppercase tracking-widest font-medium mb-0.5">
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
        <p className="text-[10px] text-slate-600 uppercase tracking-widest font-medium mb-2">League</p>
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
                  : "text-slate-500 border-white/8 hover:border-white/20 hover:text-slate-200"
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
          <div className="flex items-center justify-center h-28 text-slate-600 text-xs">
            Pick a league above
          </div>
        ) : loadingTeams ? (
          <div className="flex items-center justify-center h-28">
            <Loader2 className="w-5 h-5 text-slate-500 animate-spin" />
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
                      ? "opacity-20 cursor-not-allowed text-slate-500"
                      : "text-white/75 hover:bg-white/6 hover:text-white"
                )}
              >{t}</button>
            ))}
          </div>
        )}
      </div>
    </GlassCard>
  );
}
