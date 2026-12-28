import { useId, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { getTeamNews } from "@workspace/api-client-react";

export function MatchTeamNews({ home, away, date }: { home: string; away: string; date: string }) {
  const panelId = useId();
  const [open, setOpen] = useState(false);
  const query = useQuery({
    queryKey: ["team-news", home, away, date],
    queryFn: ({ signal }) => getTeamNews(home, away, date, signal),
    enabled: open,
    staleTime: 60_000,
    retry: false,
  });

  const news = query.data;

  return (
    <div className="mt-3 border-t border-foreground/10 pt-3">
      <button
        type="button"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((previous) => !previous)}
        className="w-full rounded-lg border border-foreground/10 px-3 py-2 text-xs font-semibold text-foreground hover:bg-foreground/5"
      >
        {open ? "Hide team news" : "Show team news"}
      </button>
      {open && (
        <div id={panelId} className="mt-3 space-y-3 text-xs">
          {query.isPending ? (
            <p role="status" className="text-muted-foreground">Checking lineups and availability…</p>
          ) : news?.status === "available" ? (
            <>
              {news.teams.map((club) => (
                <section key={club.side} className="space-y-1.5">
                  <h3 className="font-semibold">{club.team}</h3>
                  <p className="text-muted-foreground">
                    {club.startingXI.length
                      ? `Starting XI · ${club.startingXI.join(", ")}`
                      : news.source === "API-Football"
                        ? "Starting XI has not been reported."
                        : "This feed covers player availability only."}
                  </p>
                  {club.availability.length > 0 && (
                    <ul className="space-y-1 text-muted-foreground">
                      {club.availability.map((player) => (
                        <li key={player.name}>
                          {player.name} · {player.status === "Questionable" ? "Questionable" : "Unavailable"}
                          {player.reason && ` (${player.reason})`}
                        </li>
                      ))}
                    </ul>
                  )}
                </section>
              ))}
              <p className="text-muted-foreground">Source · {news.source}. Team news is shown separately from the forecast.</p>
            </>
          ) : (
            <p className="text-muted-foreground">
              {news?.status === "not_reported"
                ? "The provider hasn’t reported lineups or availability yet."
                : "Pre-match team news is unavailable for this fixture."}
            </p>
          )}
        </div>
      )}
    </div>
  );
}
