import { customFetch } from "./custom-fetch";

interface TeamNewsClub {
  side: "home" | "away";
  team: string;
  startingXI: string[];
  availability: Array<{
    name: string;
    status: "Missing Fixture" | "Questionable";
    reason?: string | null;
  }>;
}

export type TeamNewsResponse = {
  status: "available";
  source: string;
  fixtureId: number;
  kickoffAt: string;
  observedAt: string;
  teams: TeamNewsClub[];
} | {
  status: "not_configured" | "not_reported" | "fixture_unavailable" | "provider_unavailable" |
    "unsupported_league" | "outside_window";
};

export function getTeamNews(home: string, away: string, date: string, signal?: AbortSignal) {
  const params = new URLSearchParams({ league: "england", date, home, away });
  return customFetch<TeamNewsResponse>(`/api/team-news?${params}`, { method: "GET", signal });
}
