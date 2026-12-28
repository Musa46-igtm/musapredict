import { useState } from "react";
import { Link } from "wouter";
import { ArrowRight, BarChart3, CalendarDays, FlaskConical, Menu, X } from "lucide-react";
import { BrandLink } from "@/components/BrandLink";
import { ThemeToggle } from "@/components/ThemeToggle";

const stadium = `${import.meta.env.BASE_URL}images/bg-stadium.png`;
const navigation = [
  ["Analysis", "#analysis"], ["Coverage", "#coverage"], ["About", "#about"],
] as const;

const features = [
  { icon: BarChart3, title: "Match predictions", text: "Compare win, draw, and loss probabilities with expected goals, recent form, and head-to-head results." },
  { icon: CalendarDays, title: "Fixtures and team news", text: "See upcoming matches, league standings, and reported player availability for Premier League fixtures." },
  { icon: FlaskConical, title: "Cross-league simulations", text: "Explore hypothetical matchups between teams from different leagues." },
];

const leagues = [
  "Premier League", "Championship", "Bundesliga", "Serie A", "La Liga", "Ligue 1",
  "Eredivisie", "Süper Lig", "Primeira Liga", "Scottish Premiership", "Belgian Pro League", "Greek Super League",
];

export default function LandingPage() {
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <div className="min-h-screen bg-background">
      <header className="sticky top-0 z-40 border-b border-border bg-background/95 backdrop-blur">
        <div className="section-wrap flex h-17 items-center justify-between gap-3">
          <BrandLink />
          <nav aria-label="Main navigation" className="hidden items-center gap-7 text-sm font-semibold text-muted-foreground md:flex">
            {navigation.map(([label, href]) => <a key={href} href={href} className="hover:text-foreground">{label}</a>)}
          </nav>
          <div className="flex items-center gap-2">
            <ThemeToggle />
            <Link href="/predict" className="hidden min-h-11 items-center gap-2 rounded-xl bg-primary px-4 text-sm font-bold text-primary-foreground sm:inline-flex">
              Open predictor <ArrowRight className="size-4" />
            </Link>
            <button type="button" aria-label={menuOpen ? "Close navigation" : "Open navigation"}
              aria-expanded={menuOpen} aria-controls="mobile-navigation" onClick={() => setMenuOpen(!menuOpen)}
              className="icon-button md:hidden">
              {menuOpen ? <X className="size-5" /> : <Menu className="size-5" />}
            </button>
          </div>
        </div>
        {menuOpen && (
          <nav id="mobile-navigation" aria-label="Mobile navigation" className="section-wrap grid gap-1 border-t border-border py-3 md:hidden">
            {navigation.map(([label, href]) => (
              <a key={href} href={href} onClick={() => setMenuOpen(false)} className="rounded-lg px-3 py-3 text-sm font-semibold hover:bg-muted">{label}</a>
            ))}
          </nav>
        )}
      </header>

      <main>
        <section className="section-wrap grid items-center gap-9 py-12 sm:py-16 lg:grid-cols-[0.95fr_1.05fr] lg:gap-14 lg:py-22">
          <div className="min-w-0">
            <p className="mb-4 text-sm font-bold text-primary">Football analytics</p>
            <h1 className="max-w-[12ch] font-display text-[clamp(2.65rem,7vw,5rem)] font-extrabold leading-[1.03] tracking-[-0.065em]">
              A clearer view of the match.
            </h1>
            <p className="mt-5 max-w-lg text-base leading-relaxed text-muted-foreground sm:text-lg">
              Explore match probabilities, expected goals, and recent form across 12 European leagues.
            </p>
            <div className="mt-7 flex flex-wrap gap-3">
              <Link href="/predict" className="inline-flex min-h-12 items-center justify-center gap-2 rounded-xl bg-primary px-5 font-bold text-primary-foreground hover:opacity-90">
                Open predictor <ArrowRight className="size-4" />
              </Link>
              <Link href="/predict?tab=fixtures" className="inline-flex min-h-12 items-center justify-center gap-2 rounded-xl border border-border bg-card px-5 font-semibold hover:bg-muted">
                <CalendarDays className="size-4 text-primary" /> Fixtures
              </Link>
            </div>
          </div>

          <div className="hero-visual relative isolate flex min-h-66 flex-col justify-end overflow-hidden rounded-3xl border border-border sm:min-h-92 lg:min-h-108">
            <img src={stadium} alt="" className="absolute inset-0 -z-20 size-full object-cover object-center" fetchPriority="high" />
            <div className="absolute inset-0 -z-10 bg-linear-to-t from-black via-black/30 to-black/15" />
            <div className="grid grid-cols-2 gap-3 p-4 sm:p-6">
              <div className="rounded-2xl border border-white/20 bg-black/45 p-3.5 text-white backdrop-blur-sm sm:p-5">
                <p className="font-display text-3xl font-extrabold sm:text-4xl">12</p>
                <p className="mt-1 text-xs font-medium text-white/85 sm:text-sm">European leagues</p>
              </div>
              <div className="rounded-2xl border border-white/20 bg-black/45 p-3.5 text-white backdrop-blur-sm sm:p-5">
                <p className="font-display text-3xl font-extrabold sm:text-4xl">3</p>
                <p className="mt-1 text-xs font-medium text-white/85 sm:text-sm">Seasons of results</p>
              </div>
            </div>
          </div>
        </section>

        <section id="analysis" className="scroll-mt-20 border-y border-border bg-muted/60">
          <div className="section-wrap py-12 sm:py-16">
            <h2 className="font-display text-3xl font-extrabold tracking-tight sm:text-4xl">Explore the match data</h2>
            <div className="mt-6 grid gap-3 md:grid-cols-3">
              {features.map(({ icon: Icon, title, text }) => (
                <article key={title} className="rounded-2xl border border-border bg-card p-5 sm:p-6">
                  <span className="inline-flex rounded-xl bg-primary/10 p-2.5 text-primary"><Icon className="size-5" /></span>
                  <h3 className="mt-4 text-lg font-bold">{title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{text}</p>
                </article>
              ))}
            </div>
          </div>
        </section>

        <section id="coverage" className="section-wrap scroll-mt-20 py-12 sm:py-16">
          <h2 className="font-display text-3xl font-extrabold tracking-tight sm:text-4xl">League coverage</h2>
          <ul className="mt-6 grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4">
            {leagues.map((league) => (
              <li key={league} className="flex min-h-14 items-center rounded-xl border border-border bg-card px-3 py-2 text-sm font-semibold sm:px-4">{league}</li>
            ))}
          </ul>
        </section>

        <section id="about" className="scroll-mt-20 border-t border-border bg-muted/60">
          <div className="section-wrap py-12 sm:py-16">
            <h2 className="font-display text-3xl font-extrabold tracking-tight">Built by Musa</h2>
            <p className="mt-3 max-w-prose leading-relaxed text-muted-foreground">
              Musa Abubakar built Musa Predict to make football data easier to understand. Predictions are estimates based on the match history available to the model.
            </p>
            <a className="mt-4 inline-flex min-h-11 items-center gap-2 text-sm font-bold text-primary hover:underline"
              href="https://musa-v1-ai.vercel.app" target="_blank" rel="noopener noreferrer">
              Visit Musa AI <ArrowRight className="size-4" />
            </a>
          </div>
        </section>
      </main>

      <footer className="border-t border-border">
        <div className="section-wrap flex flex-wrap items-center justify-between gap-4 py-6">
          <BrandLink />
          <Link href="/predict" className="text-sm font-semibold text-primary">Open predictor</Link>
        </div>
      </footer>
    </div>
  );
}
