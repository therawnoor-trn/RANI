import { NextResponse } from "next/server";
import { raniApiConfig } from "@/lib/rani-api";
export const dynamic = "force-dynamic";

export async function GET() {
  const cfg = await raniApiConfig();
  if (!cfg) return NextResponse.json({ mode: "preview", events: [] });
  if (cfg.unauthenticated) return NextResponse.json({ error: "Sign in to view workspace activity" }, { status: 401 });
  if (!cfg.workspaceId) return NextResponse.json({ error: "Choose a workspace first" }, { status: 409 });
  try {
    const response = await fetch(`${cfg.root}/v1/connections/activity?workspace_id=${encodeURIComponent(cfg.workspaceId)}&limit=100`, { headers: cfg.headers, cache: "no-store" });
    const data = await response.json();
    if (!response.ok) return NextResponse.json({ error: "Could not load workspace activity" }, { status: response.status });
    return NextResponse.json({ mode: "live", events: Array.isArray(data) ? data : [] });
  } catch { return NextResponse.json({ error: "RANI API is unavailable" }, { status: 502 }); }
}
