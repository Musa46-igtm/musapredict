import { useEffect, useState } from "react";
import { Loader2, RefreshCw, Trophy } from "lucide-react";
import { GlassCard } from "./ui/GlassCard";

interface Standing {
  position: number;
  team: string;
  played: number;
  won: number;
  drawn: number;
  lost: number;
  goalsFor: number;
  goalsAgainst: number;
  goalDifference: number;
  points: number;
}

interface TableResponse {
  league: string;
  season: string;
  updatedAt: string;
  table: Standing[];
}

interface LeagueTableProps {
  leagueId: string;
  leagueName: string;
}

export function LeagueTable({ leagueId, leagueName }: LeagueTableProps) {
  const [data, setData] = useState<TableResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    setLoading(true);
    setError(null);
    fetch(`/api/table?league=${encodeURIComponent(leagueId)}`)
      .then(async (response) => {
        const body = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(body?.error || "Standings are unavailable right now.");
        return body as TableResponse;
      })
      .then(setData)
      .catch((err) => setError(err instanceof Error ? err.message : "Standings are unavailable right now."))
      .finally(() => setLoading(false));
  };

  useEffect(load, [leagueId]);

  return (
    <div className="w-full max-w-4xl mx-auto">
      <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="flex items-center gap-2 text-primary mb-1">
            <Trophy className="w-4 h-4" />
            <span className="text-[10px] uppercase tracking-[0.18em] font-bold">Live standings</span>
          </div>
          <h2 className="text-xl sm:text-2xl font-display font-black text-foreground">{leagueName}</h2>
          <p className="text-xs text-muted-foreground mt-1">Current season table from completed results. This does not affect predictions.</p>
        </div>
        <button onClick={load} disabled={loading} className="flex items-center gap-2 px-3 py-2 rounded-xl border border-border text-xs font-semibold text-foreground hover:text-foreground hover:bg-foreground/5 disabled:opacity-50">
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh
        </button>
      </div>

      <GlassCard className="overflow-hidden border border-border">
        {loading ? (
          <div className="flex items-center justify-center py-20"><Loader2 className="w-6 h-6 text-primary animate-spin" /></div>
        ) : error ? (
          <div className="py-16 text-center px-6"><p className="text-sm text-destructive">{error}</p><button onClick={load} className="mt-4 text-xs text-primary hover:underline">Try again</button></div>
        ) : (
          <>
            <div className="overflow-x-auto" tabIndex={0} aria-label={`${leagueName} standings`}>
              <table className="w-full text-xs tabular-nums sm:text-sm">
                <thead className="bg-foreground/5 text-[10px] uppercase tracking-wider text-muted-foreground">
                  <tr>{["#", "Team", "P", "W", "D", "L", "GD", "Pts"].map((label) => <th key={label} scope="col" className={`px-1.5 py-2.5 sm:px-3 sm:py-3 font-bold ${label === "Team" ? "text-left" : "text-center"}`}>{label}</th>)}</tr>
                </thead>
                <tbody>
                  {data?.table.map((row) => (
                    <tr key={row.team} className="border-t border-border hover:bg-foreground/4 transition-colors">
                      <td className="px-1.5 py-2.5 sm:px-3 sm:py-3 text-center text-muted-foreground font-bold">{row.position}</td>
                      <td className="px-1.5 py-2.5 sm:px-3 sm:py-3 text-left text-foreground font-semibold break-words">{row.team}</td>
                      <td className="px-1.5 py-2.5 sm:px-3 sm:py-3 text-center text-foreground">{row.played}</td>
                      <td className="px-1.5 py-2.5 sm:px-3 sm:py-3 text-center text-success">{row.won}</td>
                      <td className="px-1.5 py-2.5 sm:px-3 sm:py-3 text-center text-foreground">{row.drawn}</td>
                      <td className="px-1.5 py-2.5 sm:px-3 sm:py-3 text-center text-destructive">{row.lost}</td>
                      <td className="px-1.5 py-2.5 sm:px-3 sm:py-3 text-center text-foreground">{row.goalDifference > 0 ? `+${row.goalDifference}` : row.goalDifference}</td>
                      <td className="px-1.5 py-2.5 sm:px-3 sm:py-3 text-center text-primary font-black">{row.points}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {data?.updatedAt && <p className="px-4 py-3 text-[10px] text-muted-foreground border-t border-border">Updated {new Date(data.updatedAt).toLocaleString()} · Source: completed match results</p>}
          </>
        )}
      </GlassCard>
    </div>
  );
}
