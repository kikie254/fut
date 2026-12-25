export const runtime = "nodejs";
export const maxDuration = 60;

const LEAGUES = [
  { code: "en.1.json", seasonType: "european" },
  { code: "en.2.json", seasonType: "european" },
  { code: "de.1.json", seasonType: "european" },
  { code: "es.1.json", seasonType: "european" },
  { code: "fr.1.json", seasonType: "european" },
  { code: "it.1.json", seasonType: "european" },
  { code: "nl.1.json", seasonType: "european" },
  { code: "pt.1.json", seasonType: "european" },
  { code: "br.1.json", seasonType: "calendar" },
] as const;

function currentEuropeanSeason(now = new Date()): string {
  const year = now.getUTCFullYear();
  const month = now.getUTCMonth() + 1;
  const start = month >= 7 ? year : year - 1;
  return `${start}-${String(start + 1).slice(-2)}`;
}

export async function GET(request: Request) {
  const cronSecret = process.env.CRON_SECRET;
  const authorization = request.headers.get("authorization") ?? "";
  if (!cronSecret || authorization !== `Bearer ${cronSecret}`) {
    return Response.json({ error: "Unauthorized" }, { status: 401 });
  }

  const adminSecret = process.env.FUT_ADMIN_SECRET;
  if (!adminSecret) {
    return Response.json({ error: "Import service is not configured" }, { status: 503 });
  }

  const origin = new URL(request.url).origin;
  const bypassSecret = process.env.VERCEL_AUTOMATION_BYPASS_SECRET;
  const now = new Date();
  const results = await Promise.all(
    LEAGUES.map(async ({ code: league, seasonType }) => {
      const season = seasonType === "calendar"
        ? String(now.getUTCFullYear())
        : currentEuropeanSeason(now);
      try {
        const headers: Record<string, string> = {
          Authorization: `Bearer ${adminSecret}`,
          "Content-Type": "application/json",
        };
        if (bypassSecret) {
          headers["x-vercel-protection-bypass"] = bypassSecret;
        }
        const response = await fetch(`${origin}/api/import_openfootball`, {
          method: "POST",
          headers,
          body: JSON.stringify({ season, league }),
          cache: "no-store",
          signal: AbortSignal.timeout(45_000),
        });
        const body = await response.json().catch(() => ({ detail: "Importer returned invalid JSON." }));
        return { league, season, http_status: response.status, ...body };
      } catch (error) {
        return {
          league,
          season,
          http_status: 0,
          detail: error instanceof Error ? error.message : "Unknown import error",
        };
      }
    }),
  );

  let optionalProvider: Record<string, unknown> = { status: "skipped_not_configured" };
  if (process.env.FOOTBALL_DATA_API_TOKEN) {
    try {
      const headers: Record<string, string> = {};
      if (bypassSecret) headers["x-vercel-protection-bypass"] = bypassSecret;
      const discovery = await fetch(`${origin}/api/fixtures?mode=competitions`, {
        headers,
        cache: "no-store",
        signal: AbortSignal.timeout(15_000),
      });
      const discovered = await discovery.json().catch(() => ({}));
      if (!discovery.ok) throw new Error(discovered.message || "Competition discovery failed.");
      const available = new Set<string>(
        (discovered.data || []).map((item: { code?: string }) => item.code).filter(Boolean),
      );
      const requested = (process.env.FOOTBALL_DATA_COMPETITIONS || "PL,BL1,PD,SA,FL1")
        .split(",").map((item) => item.trim().toUpperCase()).filter(Boolean);
      const selected = requested.filter((code) => available.has(code)).slice(0, 8);
      const optionalResults = await Promise.all(selected.map(async (competition) => {
        try {
          const response = await fetch(`${origin}/api/import_football_data`, {
            method: "POST",
            headers: {
              Authorization: `Bearer ${adminSecret}`,
              "Content-Type": "application/json",
              ...(bypassSecret ? { "x-vercel-protection-bypass": bypassSecret } : {}),
            },
            body: JSON.stringify({ competition }),
            cache: "no-store",
            signal: AbortSignal.timeout(45_000),
          });
          const body = await response.json().catch(() => ({ detail: "Optional importer returned invalid JSON." }));
          return { competition, http_status: response.status, ...body };
        } catch (error) {
          return {
            competition,
            http_status: 0,
            detail: error instanceof Error ? error.message : "Unknown optional import error",
          };
        }
      }));
      optionalProvider = {
        status: optionalResults.every((item) => item.http_status === 200) ? "success" : "partial_failure",
        provider: "football-data.org",
        requested_competitions: requested,
        available_competitions: [...available],
        attempted: optionalResults.length,
        succeeded: optionalResults.filter((item) => item.http_status === 200).length,
        results: optionalResults,
      };
    } catch (error) {
      optionalProvider = {
        status: "unavailable",
        provider: "football-data.org",
        detail: error instanceof Error ? error.message : "Optional provider discovery failed.",
      };
    }
  }

  const failed = results.filter((item) => item.http_status !== 200);
  const coreSucceeded = failed.length === 0;
  return Response.json(
    {
      status: coreSucceeded
        ? (optionalProvider.status === "partial_failure" || optionalProvider.status === "unavailable"
          ? "success_with_optional_warnings" : "success")
        : "partial_failure",
      seasons: {
        european: currentEuropeanSeason(now),
        calendar: String(now.getUTCFullYear()),
      },
      started_at: now.toISOString(),
      competitions_attempted: results.length,
      competitions_succeeded: results.length - failed.length,
      results,
      optional_provider: optionalProvider,
    },
    { status: coreSucceeded ? 200 : 500 },
  );
}
