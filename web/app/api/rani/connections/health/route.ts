import { NextResponse } from "next/server";
import { raniApiConfig } from "@/lib/rani-api";
export const dynamic = "force-dynamic";
export async function GET() {
  const cfg = await raniApiConfig();
  if (!cfg) return NextResponse.json({ error: "RANI API is not configured" }, { status: 503 });
  if (cfg.unauthenticated) return NextResponse.json({ error: "Sign in required" }, { status: 401 });
  if (!cfg.workspaceId) return NextResponse.json({ error: "Choose a workspace first" }, { status: 409 });
  try {
    const response = await fetch(`${cfg.root}/v1/connections/health?workspace_id=${encodeURIComponent(cfg.workspaceId)}`, { headers: cfg.headers, cache: "no-store" });
    return NextResponse.json(await response.json(), { status: response.status });
  } catch { return NextResponse.json({ error: "Could not load integration health" }, { status: 502 }); }
}
