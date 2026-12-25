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
] as const;xport const runtime = "nodejs";
export const maxDuration = 60;

const LEAGUES = [
  "en.1.json",
  "en.2.json",
  "de.1.json",
  "es.1.json",
  "fr.1.json",
  "it.1.json",
  "nl.1.json",
  "pt.1.json",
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
      const season = seasonType === "calendar" ? String(now.getUTCFullYear()) : currentEuropeanSeason(now);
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
        return { league, http_status: response.status, ...body };
      } catch (error) {
        return {
          league,
          http_status: 0,
          detail: error instanceof Error ? error.message : "Unknown import error",
        };
      }
    }),
  );

  const failed = results.filter((item) => item.http_status !== 200);
  return Response.json(
    {
      status: failed.length === 0 ? "success" : "partial_failure",
      seasons: { european: currentEuropeanSeason(now), calendar: String(now.getUTCFullYear()) },
      started_at: new Date().toISOString(),
      competitions_attempted: results.length,
      competitions_succeeded: results.length - failed.length,
      results,
    },
    { status: failed.length === 0 ? 200 : 500 },
  );
}
