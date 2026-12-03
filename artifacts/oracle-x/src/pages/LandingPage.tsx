import React, { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "wouter";
import { motion, useInView, AnimatePresence } from "framer-motion";
import { OracleLogoIcon } from "@/components/OracleLogo";
import { cn } from "@/lib/utils";
import {
  ChevronRight, FlaskConical, Swords, TrendingUp,
  Target, ShieldCheck, BarChart3, Zap, Activity,
  Menu, X, Globe, Sparkles, ArrowRight, Moon, Sun, MessageSquare,
  Calendar, User, LogOut
} from "lucide-react";
import { useTheme } from "@/context/ThemeContext";
import { useAuth } from "@/context/AuthContext";

const BG_IMAGE_URL = `${import.meta.env.BASE_URL}images/bg-stadium.png`;

// ── Animated counter ──────────────────────────────────────────────────────────
function CountUp({ end, suffix = "" }: { end: number; suffix?: string }) {
  const [val, setVal] = useState(0);
  const ref = useRef<HTMLSpanElement>(null);
  const inView = useInView(ref, { once: true, margin: "-20px" });
  useEffect(() => {
    if (!inView) return;
    let start = 0;
    // 20 steps × 16ms = ~320ms — snappy, not mid-animation in screenshots
    const steps = 20;
    const step = end / steps;
    const timer = setInterval(() => {
      start += step;
      if (start >= end) { setVal(end); clearInterval(timer); }
      else setVal(Math.floor(start));
    }, 16);
    return () => clearInterval(timer);
  }, [inView, end]);
  return <span ref={ref}>{val}{suffix}</span>;
}

// ── Section fade-in wrapper ───────────────────────────────────────────────────
function FadeIn({ children, delay = 0, className = "" }: { children: React.ReactNode; delay?: number; className?: string }) {
  const ref = useRef(null);
  const inView = useInView(ref, { once: true, margin: "-40px" });
  return (
    <motion.div
      ref={ref}
      initial={{ opacity: 0, y: 24 }}
      animate={inView ? { opacity: 1, y: 0 } : {}}
      transition={{ duration: 0.55, delay, ease: "easeOut" }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

// ── Data ──────────────────────────────────────────────────────────────────────
const FEATURES = [
  { icon: BarChart3,    color: "text-primary",    bg: "bg-primary/10",   border: "border-primary/20",   title: "Bivariate Poisson Model", desc: "Karlis & Ntzoufras (2003) implementation — the academic gold standard for football score prediction." },
  { icon: Activity,     color: "text-amber-400",  bg: "bg-amber-400/10", border: "border-amber-400/20", title: "3-Season Elo Ratings",      desc: "Real-time team strength built from 3 seasons of results, dynamically updated after each fixture." },
  { icon: Target,       color: "text-emerald-400",bg: "bg-emerald-400/10",border: "border-emerald-400/20",title: "5 Betting Markets",         desc: "Double Chance, BTTS, Over 1.5, Win to Nil, and Correct Score — all derived from one coherent model." },
  { icon: FlaskConical, color: "text-violet-400", bg: "bg-violet-400/10",border: "border-violet-400/20", title: "Simulation Mode",           desc: "Pit teams from entirely different leagues against each other using merged Elo and averaged parameters." },
  { icon: TrendingUp,   color: "text-rose-400",   bg: "bg-rose-400/10",  border: "border-rose-400/20",  title: "Team Form Badges",          desc: "Last 5 match results displayed for both teams — quick momentum read before diving into the numbers." },
  { icon: Swords,       color: "text-primary",   bg: "bg-primary/10",  border: "border-primary/20",  title: "Head to Head History",      desc: "Up to 6 recent H2H meetings with actual scorelines, dates, and a win/draw/win record tally." },
];

const STEPS = [
  { n: "01", title: "Pick Your Match",       desc: "Choose a league, select home and away teams from real squad data — or switch to Simulation mode to cross leagues." },
  { n: "02", title: "Engine Analyses",       desc: "Bivariate Poisson, 3-season Elo, exponential decay form, venue advantage, H2H blending, and set-piece modifiers — all in milliseconds." },
  { n: "03", title: "Read Your Prediction",  desc: "5 markets with probabilities, a confidence score, per-team xG, form badges, and the last 6 H2H results — everything in one card." },
];

const LEAGUES = [
  { flag: "🏴󠁧󠁢󠁥󠁮󠁧󠁿", name: "Premier League" },
  { flag: "🏴󠁧󠁢󠁥󠁮󠁧󠁿", name: "Championship" },
  { flag: "🇩🇪", name: "Bundesliga" },
  { flag: "🇮🇹", name: "Serie A" },
  { flag: "🇪🇸", name: "La Liga" },
  { flag: "🇫🇷", name: "Ligue 1" },
  { flag: "🇳🇱", name: "Eredivisie" },
  { flag: "🇹🇷", name: "Süper Lig" },
  { flag: "🇵🇹", name: "Primeira Liga" },
  { flag: "🏴󠁧󠁢󠁳󠁣󠁴󠁿", name: "Scottish Prem" },
  { flag: "🇧🇪", name: "Belgian Pro" },
  { flag: "🇬🇷", name: "Greek Super League" },
];

// ── Component ─────────────────────────────────────────────────────────────────
export default function LandingPage() {
  const [, navigate] = useLocation();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const { theme, toggle } = useTheme();
  const { user, isAuthenticated, logout } = useAuth();

  useEffect(() => {
    const fn = () => setScrolled(window.scrollY > 40);
    window.addEventListener("scroll", fn, { passive: true });
    return () => window.removeEventListener("scroll", fn);
  }, []);

  const scrollTo = (id: string) => {
    setMobileMenuOpen(false);
    document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  return (
    <div className="min-h-screen bg-background text-foreground overflow-x-hidden">
      {/* Background */}
      <div className="fixed inset-0 z-0 pointer-events-none">
        <img src={BG_IMAGE_URL} alt="" className="w-full h-full object-cover opacity-10 mix-blend-overlay" />
        <div className="absolute inset-0 bg-gradient-to-b from-background/60 via-background/80 to-background" />
        <div className="absolute inset-0 bg-[linear-gradient(to_right,hsl(var(--foreground)/0.03)_1px,transparent_1px),linear-gradient(to_bottom,hsl(var(--foreground)/0.03)_1px,transparent_1px)] bg-[size:40px_40px]" />
      </div>

      {/* ── NAVBAR ─────────────────────────────────────────────── */}
      <nav className={cn(
        "fixed top-0 inset-x-0 z-50 transition-all duration-300",
        scrolled ? "bg-background/80 backdrop-blur-xl border-b border-foreground/5 shadow-lg" : "bg-transparent"
      )}>
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
          {/* Logo */}
          <div className="flex items-center gap-3">
            <div className="flex items-center justify-center w-9 h-9 rounded-xl bg-gradient-to-br from-primary/25 to-primary/5 border border-primary/20 shadow-[0_0_20px_rgba(var(--primary),0.25)]">
              <OracleLogoIcon size={20} />
            </div>
            <span className="text-xl font-display font-black tracking-tight text-foreground">
              MUSA <span className="text-primary">PREDICT</span>
            </span>
          </div>

          {/* Desktop nav */}
          <div className="hidden md:flex items-center gap-8">
            <button onClick={() => scrollTo("features")} className="text-muted-foreground hover:text-foreground text-sm font-medium transition-colors">Features</button>
            <button onClick={() => scrollTo("how-it-works")} className="text-muted-foreground hover:text-foreground text-sm font-medium transition-colors">How it Works</button>
            <button onClick={() => scrollTo("leagues")} className="text-muted-foreground hover:text-foreground text-sm font-medium transition-colors">Leagues</button>
            <button onClick={() => scrollTo("about")} className="text-muted-foreground hover:text-foreground text-sm font-medium transition-colors">About</button>
          </div>

          {/* CTA & Theme */}
          <div className="hidden md:flex items-center gap-3">
            <button
              onClick={toggle}
              className="p-2 rounded-xl text-muted-foreground hover:text-foreground hover:bg-foreground/5 transition-colors"
            >
              {theme === 'cream' ? <Moon className="w-4 h-4" /> : <Sun className="w-4 h-4" />}
            </button>
            {isAuthenticated && user ? (
              <>
                <button
                  onClick={() => navigate("/predict")}
                  className="flex items-center gap-2 px-5 py-2.5 bg-primary text-primary-foreground text-sm font-bold rounded-xl shadow-[0_0_20px_rgba(var(--primary),0.4)] hover:brightness-110 transition-all"
                >
                  Go to Predict <ArrowRight className="w-3.5 h-3.5" />
                </button>
                <div className="flex items-center gap-2 pl-1 border-l border-foreground/10">
                  <div className="flex items-center justify-center w-8 h-8 rounded-full bg-primary/20 border border-primary/30 text-primary text-xs font-bold">
                    {(user.firstName || user.email || "M").slice(0, 1).toUpperCase()}
                  </div>
                  <button
                    onClick={logout}
                    className="p-1.5 rounded-lg text-muted-foreground hover:text-foreground hover:bg-foreground/5 transition-colors"
                    title="Sign out"
                  >
                    <LogOut className="w-3.5 h-3.5" />
                  </button>
                </div>
              </>
            ) : (
              <>
                <button
                  onClick={() => navigate("/predict")}
                  className="text-foreground/80 hover:text-foreground text-sm font-medium transition-colors px-3 py-2"
                >
                  Sign In
                </button>
                <button
                  onClick={() => navigate("/predict")}
                  className="flex items-center gap-2 px-5 py-2.5 bg-primary text-primary-foreground text-sm font-bold rounded-xl shadow-[0_0_20px_rgba(var(--primary),0.4)] hover:brightness-110 transition-all"
                >
                  Get Started <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </>
            )}
          </div>

          {/* Mobile burger */}
          <div className="flex md:hidden items-center gap-2">
            <button
              onClick={toggle}
              className="p-2 rounded-xl text-muted-foreground hover:text-foreground"
            >
              {theme === 'cream' ? <Moon className="w-5 h-5" /> : <Sun className="w-5 h-5" />}
            </button>
            <button
              className="p-2 text-muted-foreground hover:text-foreground"
              onClick={() => setMobileMenuOpen(v => !v)}
            >
              {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>

        {/* Mobile menu */}
        <AnimatePresence>
          {mobileMenuOpen && (
            <motion.div
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              exit={{ opacity: 0, height: 0 }}
              className="md:hidden bg-background/95 backdrop-blur-xl border-b border-foreground/5 overflow-hidden"
            >
              <div className="max-w-7xl mx-auto px-4 py-4 space-y-1">
                {[["Features","features"],["How it Works","how-it-works"],["Leagues","leagues"],["About","about"]].map(([label, id]) => (
                  <button key={id} onClick={() => scrollTo(id)} className="w-full text-left px-3 py-3 text-muted-foreground hover:text-foreground hover:bg-foreground/5 rounded-lg text-sm font-medium transition-colors">
                    {label}
                  </button>
                ))}
                <div className="pt-2 border-t border-foreground/5 flex flex-col gap-2">
                  {isAuthenticated && user ? (
                    <>
                      {/* Profile row */}
                      <div className="flex items-center gap-3 px-3 py-2.5 rounded-xl bg-foreground/5 border border-foreground/8">
                        <div className="w-8 h-8 rounded-full bg-primary/20 border border-primary/30 flex items-center justify-center text-primary font-bold text-sm shrink-0">
                          {(user.firstName?.[0] || user.email?.[0] || "U").toUpperCase()}
                        </div>
                        <div className="min-w-0">
                          <p className="text-foreground text-sm font-semibold truncate">{user.firstName || user.email?.split("@")[0] || "User"}</p>
                          {user.email && <p className="text-muted-foreground text-xs truncate">{user.email}</p>}
                        </div>
                      </div>
                      <button
                        onClick={() => { setMobileMenuOpen(false); navigate("/predict"); }}
                        className="w-full px-4 py-3 bg-primary text-primary-foreground text-sm font-bold rounded-xl text-center"
                      >
                        Open Predictor →
                      </button>
                      <button
                        onClick={() => { setMobileMenuOpen(false); logout(); }}
                        className="w-full px-4 py-2.5 text-muted-foreground hover:text-foreground text-sm font-medium rounded-xl border border-foreground/8 hover:border-foreground/20 flex items-center justify-center gap-2 transition-colors"
                      >
                        <LogOut className="w-4 h-4" /> Sign Out
                      </button>
                    </>
                  ) : (
                    <>
                      <button
                        onClick={() => { setMobileMenuOpen(false); navigate("/predict"); }}
                        className="w-full px-4 py-2.5 text-foreground/80 text-sm font-medium rounded-xl border border-foreground/10 hover:border-foreground/25 transition-colors"
                      >
                        Sign In
                      </button>
                      <button
                        onClick={() => { setMobileMenuOpen(false); navigate("/predict"); }}
                        className="w-full px-4 py-3 bg-primary text-primary-foreground text-sm font-bold rounded-xl text-center"
                      >
                        Get Started →
                      </button>
                    </>
                  )}
                </div>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </nav>

      {/* ── HERO ───────────────────────────────────────────────── */}
      <section className="relative z-10 flex flex-col items-center justify-center text-center px-4 pt-32 pb-14">
        {/* Badge */}
        <motion.div
          initial={{ opacity: 0, y: -10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5 }}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-primary/10 border border-primary/25 text-primary text-xs font-bold uppercase tracking-widest mb-7"
        >
          <Sparkles className="w-3.5 h-3.5" />
          Predictions by Musa.
        </motion.div>

        {/* Headline */}
        <motion.h1
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.65, delay: 0.1 }}
          className="font-display font-black text-[2.2rem] xs:text-5xl sm:text-6xl md:text-7xl text-foreground leading-[1] tracking-tight mb-5 w-full"
        >
          Predict Football.
          <br />
          <span className="text-primary drop-shadow-[0_0_30px_rgba(var(--primary),0.3)]">
            Mathematically.
          </span>
        </motion.h1>

        {/* Subheading */}
        <motion.p
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.65, delay: 0.2 }}
          className="text-muted-foreground text-base sm:text-lg max-w-xl leading-relaxed mb-8"
        >
          AI-powered match predictions across <span className="text-foreground font-semibold">12 European leagues</span>. Built by a football fanatic for fans who want real data, not just vibes.
        </motion.p>

        {/* CTA buttons */}
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.3 }}
          className="flex flex-col sm:flex-row items-center gap-3 w-full max-w-xs sm:max-w-none"
        >
          <button
            onClick={() => navigate("/predict")}
            className="group relative flex items-center justify-center gap-3 w-full sm:w-auto px-8 py-4 bg-primary text-primary-foreground font-bold text-base rounded-2xl overflow-hidden shadow-[0_0_40px_rgba(var(--primary),0.3)] hover:shadow-[0_0_60px_rgba(var(--primary),0.5)] hover:brightness-110 transition-all duration-300"
          >
            <div className="absolute inset-0 bg-gradient-to-r from-transparent via-foreground/15 to-transparent -translate-x-full group-hover:translate-x-full transition-transform duration-700" />
            <Target className="w-5 h-5" />
            <span className="relative z-10">
              {isAuthenticated ? "Open Predictor" : "Start Predicting"}
            </span>
          </button>
          {!isAuthenticated && (
            <button
              onClick={() => navigate("/predict")}
              className="flex items-center justify-center gap-2 w-full sm:w-auto px-6 py-4 text-muted-foreground hover:text-foreground border border-foreground/10 hover:border-foreground/25 rounded-2xl font-semibold text-sm transition-all"
            >
              Sign In <ChevronRight className="w-4 h-4" />
            </button>
          )}
          {isAuthenticated && (
            <button
              onClick={() => scrollTo("today-teaser")}
              className="flex items-center justify-center gap-2 w-full sm:w-auto px-6 py-4 text-muted-foreground hover:text-foreground border border-foreground/10 hover:border-foreground/25 rounded-2xl font-semibold text-sm transition-all"
            >
              Today's Matches <ChevronRight className="w-4 h-4" />
            </button>
          )}
        </motion.div>
      </section>

      {/* ── STATS BAR ──────────────────────────────────────────── */}
      <section className="relative z-10 py-10 border-y border-foreground/5 bg-foreground/2 backdrop-blur-sm">
        <div className="max-w-5xl mx-auto px-4 grid grid-cols-2 md:grid-cols-4 gap-8 text-center">
          {[
            { value: 12, suffix: "", label: "Leagues Covered" },
            { value: 3, suffix: "+", label: "Seasons of Data" },
            { value: 5, suffix: "", label: "Betting Markets" },
            { value: 95, suffix: "%+", label: "Accuracy Goal" },
          ].map((s, i) => (
            <FadeIn key={i} delay={i * 0.08}>
              <p className="text-4xl sm:text-5xl font-display font-black text-primary leading-none mb-1">
                <CountUp end={s.value} suffix={s.suffix} />
              </p>
              <p className="text-xs text-muted-foreground uppercase tracking-widest font-medium">{s.label}</p>
            </FadeIn>
          ))}
        </div>
      </section>

      {/* ── FEATURES ───────────────────────────────────────────── */}
      <section id="features" className="relative z-10 py-24 px-4">
        <div className="max-w-7xl mx-auto">
          <FadeIn className="text-center mb-14">
            <p className="text-[11px] text-primary uppercase tracking-[0.22em] font-bold mb-3">Engine Capabilities</p>
            <h2 className="font-display font-black text-3xl sm:text-4xl text-foreground">Built for serious analysis</h2>
            <p className="text-muted-foreground text-base mt-3 max-w-xl mx-auto">Every feature traces back to the same underlying Poisson model — giving you confidence in the numbers.</p>
          </FadeIn>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {FEATURES.map((f, i) => {
              const Icon = f.icon;
              return (
                <FadeIn key={i} delay={i * 0.07}>
                  <div className={cn(
                    "p-6 rounded-2xl border bg-foreground/3 hover:bg-foreground/5 transition-all duration-200 group h-full",
                    f.border
                  )}>
                    <div className={cn("inline-flex p-3 rounded-xl mb-4", f.bg)}>
                      <Icon className={cn("w-5 h-5", f.color)} />
                    </div>
                    <h3 className="text-foreground font-bold text-base mb-2 group-hover:text-primary transition-colors">{f.title}</h3>
                    <p className="text-muted-foreground text-sm leading-relaxed">{f.desc}</p>
                  </div>
                </FadeIn>
              );
            })}
          </div>
        </div>
      </section>

      {/* ── HOW IT WORKS ───────────────────────────────────────── */}
      <section id="how-it-works" className="relative z-10 py-24 px-4 border-y border-foreground/5 bg-foreground/2">
        <div className="max-w-5xl mx-auto">
          <FadeIn className="text-center mb-14">
            <p className="text-[11px] text-primary uppercase tracking-[0.22em] font-bold mb-3">Simple Process</p>
            <h2 className="font-display font-black text-3xl sm:text-4xl text-foreground">Three steps to a prediction</h2>
          </FadeIn>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 relative">
            {/* Connector line on desktop */}
            <div className="hidden md:block absolute top-10 left-[calc(16.67%+1rem)] right-[calc(16.67%+1rem)] h-px bg-gradient-to-r from-primary/20 via-primary/40 to-primary/20" />

            {STEPS.map((s, i) => (
              <FadeIn key={i} delay={i * 0.15}>
                <div className="flex flex-col items-center text-center p-6 rounded-2xl bg-foreground/3 border border-foreground/5 hover:border-primary/25 transition-all group">
                  <div className="relative flex items-center justify-center w-14 h-14 rounded-2xl bg-gradient-to-br from-primary/20 to-primary/5 border border-primary/25 mb-5 shadow-[0_0_20px_rgba(var(--primary),0.2)] group-hover:shadow-[0_0_30px_rgba(var(--primary),0.35)] transition-shadow">
                    <span className="font-display font-black text-xl text-primary">{s.n}</span>
                  </div>
                  <h3 className="text-foreground font-bold text-base mb-2">{s.title}</h3>
                  <p className="text-muted-foreground text-sm leading-relaxed">{s.desc}</p>
                </div>
              </FadeIn>
            ))}
          </div>
        </div>
      </section>

      {/* ── LEAGUES ────────────────────────────────────────────── */}
      <section id="leagues" className="relative z-10 py-24 px-4">
        <div className="max-w-5xl mx-auto">
          <FadeIn className="text-center mb-12">
            <p className="text-[11px] text-primary uppercase tracking-[0.22em] font-bold mb-3">Coverage</p>
            <h2 className="font-display font-black text-3xl sm:text-4xl text-foreground">12 European Leagues</h2>
            <p className="text-muted-foreground text-sm mt-3">From the Premier League to the Greek Super League — all with 3+ seasons of historical data.</p>
          </FadeIn>

          <div className="flex flex-wrap justify-center gap-3">
            {LEAGUES.map((lg, i) => (
              <FadeIn key={i} delay={i * 0.04}>
                <div className="flex items-center gap-2.5 px-4 py-2.5 rounded-xl bg-foreground/5 border border-foreground/10 hover:border-primary/30 hover:bg-foreground/10 transition-all cursor-default group">
                  <span className="text-xl">{lg.flag}</span>
                  <span className="text-foreground/80 text-sm font-semibold group-hover:text-foreground transition-colors">{lg.name}</span>
                </div>
              </FadeIn>
            ))}
          </div>
        </div>
      </section>

      {/* ── ABOUT MUSA ─────────────────────────────────────────── */}
      <section id="about" className="relative z-10 py-24 px-4 bg-foreground/2 border-y border-foreground/5">
        <div className="max-w-3xl mx-auto text-center">
          <FadeIn>
            <p className="text-[11px] text-primary uppercase tracking-[0.22em] font-bold mb-3">The Creator</p>
            <h2 className="font-display font-black text-3xl sm:text-4xl text-foreground mb-6">Built by Musa</h2>
            <div className="p-8 sm:p-10 rounded-3xl bg-card border border-border shadow-xl mb-10 relative overflow-hidden">
              <div className="absolute top-0 left-0 w-full h-1 bg-gradient-to-r from-primary to-accent" />
              <p className="text-lg sm:text-xl text-foreground font-medium leading-relaxed italic mb-6 text-left">
                "Hi, I'm Musa Abubakar — a young guy who's obsessed with football predictions. I built Musa Predict because I wanted a tool that actually makes sense of the data and gives you real insight, not just vibes. Every feature here is something I personally needed to make better decisions."
              </p>
              <div className="flex justify-start items-center gap-4">
                <div className="w-12 h-12 rounded-full bg-primary/20 flex items-center justify-center text-primary font-display font-bold text-xl border border-primary/30">
                  M
                </div>
                <div className="text-left">
                  <p className="text-foreground font-bold">Musa Abubakar</p>
                  <p className="text-muted-foreground text-sm">Founder & Developer</p>
                </div>
              </div>
            </div>

            <a
              href="https://musa-v1-ai.vercel.app"
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-3 px-8 py-4 rounded-2xl bg-accent/10 border border-accent/30 text-accent font-bold text-base hover:bg-accent/20 hover:border-accent/50 transition-all group shadow-[0_0_30px_rgba(var(--accent),0.15)] hover:shadow-[0_0_40px_rgba(var(--accent),0.3)]"
            >
              <MessageSquare className="w-5 h-5" />
              Want to chat with my AI? Visit Musa AI
              <ChevronRight className="w-4 h-4 group-hover:translate-x-1 transition-transform" />
            </a>
          </FadeIn>
        </div>
      </section>

      {/* ── TODAY'S MATCHES TEASER ─────────────────────────────── */}
      <section id="today-teaser" className="relative z-10 py-24 px-4">
        <div className="max-w-2xl mx-auto text-center">
          <FadeIn>
            <Calendar className="w-12 h-12 text-primary mx-auto mb-6 opacity-80" />
            <h2 className="font-display font-black text-3xl sm:text-4xl text-foreground mb-4">See today's live fixtures.</h2>
            <p className="text-muted-foreground text-base mb-8">
              Click any match and predict instantly. No more searching through menus.
            </p>
            <button
              onClick={() => navigate("/predict")}
              className="px-8 py-3.5 bg-foreground/5 hover:bg-foreground/10 text-foreground border border-foreground/10 rounded-xl font-bold transition-colors"
            >
              View Today's Matches
            </button>
          </FadeIn>
        </div>
      </section>

      {/* ── CTA — only shown when NOT signed in ─────────────────── */}
      {!isAuthenticated && (
        <section className="relative z-10 py-24 px-4 border-t border-foreground/5 bg-gradient-to-b from-transparent to-primary/5">
          <FadeIn>
            <div className="max-w-2xl mx-auto text-center">
              <h2 className="font-display font-black text-4xl sm:text-5xl text-foreground mb-6">
                Ready to predict?
              </h2>
              <p className="text-muted-foreground text-base mb-10 max-w-lg mx-auto">
                Create an account or sign in to access the full prediction engine.
              </p>
              <button
                onClick={() => navigate("/predict")}
                className="group relative inline-flex items-center gap-3 px-10 py-5 bg-primary text-primary-foreground font-bold text-base rounded-2xl overflow-hidden shadow-[0_0_50px_rgba(var(--primary),0.4)] hover:shadow-[0_0_80px_rgba(var(--primary),0.6)] hover:brightness-110 transition-all duration-300"
              >
                <div className="absolute inset-0 bg-gradient-to-r from-transparent via-foreground/15 to-transparent -translate-x-full group-hover:translate-x-full transition-transform duration-700" />
                <span className="relative z-10">Open sign in</span>
                <ArrowRight className="w-5 h-5 relative z-10 group-hover:translate-x-1 transition-transform" />
              </button>
            </div>
          </FadeIn>
        </section>
      )}

      {/* ── Welcome-back CTA — shown when signed in ─────────────── */}
      {isAuthenticated && user && (
        <section className="relative z-10 py-24 px-4 border-t border-foreground/5 bg-gradient-to-b from-transparent to-primary/5">
          <FadeIn>
            <div className="max-w-2xl mx-auto text-center">
              <div className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-primary/10 border border-primary/25 text-primary text-xs font-bold uppercase tracking-widest mb-6">
                <Sparkles className="w-3.5 h-3.5" />
                Welcome back, {user.firstName || user.email?.split("@")[0] || "friend"}!
              </div>
              <h2 className="font-display font-black text-4xl sm:text-5xl text-foreground mb-6">
                Ready to run a prediction?
              </h2>
              <p className="text-muted-foreground text-base mb-10 max-w-lg mx-auto">
                Your session is active. Jump straight into the predictor or check today's live fixtures.
              </p>
              <div className="flex flex-col sm:flex-row items-center justify-center gap-3">
                <button
                  onClick={() => navigate("/predict")}
                  className="group relative inline-flex items-center gap-3 px-10 py-5 bg-primary text-primary-foreground font-bold text-base rounded-2xl overflow-hidden shadow-[0_0_50px_rgba(var(--primary),0.4)] hover:shadow-[0_0_80px_rgba(var(--primary),0.6)] hover:brightness-110 transition-all duration-300"
                >
                  <div className="absolute inset-0 bg-gradient-to-r from-transparent via-foreground/15 to-transparent -translate-x-full group-hover:translate-x-full transition-transform duration-700" />
                  <Target className="w-5 h-5 relative z-10" />
                  <span className="relative z-10">Open Predictor</span>
                  <ArrowRight className="w-5 h-5 relative z-10 group-hover:translate-x-1 transition-transform" />
                </button>
                <button
                  onClick={() => scrollTo("today-teaser")}
                  className="inline-flex items-center gap-2 px-8 py-5 text-muted-foreground hover:text-foreground border border-foreground/10 hover:border-foreground/25 rounded-2xl font-semibold text-base transition-all"
                >
                  <Calendar className="w-4 h-4" />
                  Today's Fixtures
                </button>
              </div>
            </div>
          </FadeIn>
        </section>
      )}

      {/* ── FOOTER ─────────────────────────────────────────────── */}
      <footer className="relative z-10 border-t border-foreground/10 py-10 px-4 bg-background">
        <div className="max-w-7xl mx-auto flex flex-col md:flex-row items-center justify-between gap-6">
          <div className="flex items-center gap-2.5">
            <OracleLogoIcon size={20} />
            <span className="text-foreground font-bold tracking-tight text-lg">MUSA <span className="text-primary">PREDICT</span></span>
          </div>
          <div className="flex flex-wrap items-center justify-center gap-6">
            <button onClick={() => scrollTo("features")} className="text-muted-foreground hover:text-foreground text-sm font-medium transition-colors">Features</button>
            <button onClick={() => scrollTo("how-it-works")} className="text-muted-foreground hover:text-foreground text-sm font-medium transition-colors">How it Works</button>
            <button onClick={() => scrollTo("about")} className="text-muted-foreground hover:text-foreground text-sm font-medium transition-colors">About</button>
            <a href="https://musa-v1-ai.vercel.app" target="_blank" rel="noopener noreferrer" className="text-accent hover:text-accent/80 text-sm font-bold transition-colors">Musa AI</a>
          </div>
          <p className="text-muted-foreground text-xs text-center md:text-right max-w-xs">
            For entertainment purposes only · Not financial advice
          </p>
        </div>
      </footer>
    </div>
  );
}
