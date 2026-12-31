import { NextRequest, NextResponse } from "next/server";
import { raniApiConfig } from "@/lib/rani-api";
export const dynamic = "force-dynamic";
export async function GET() {
  const cfg = await raniApiConfig();
  if (!cfg || cfg.unauthenticated) return NextResponse.json({ error: "Sign in required" }, { status: 401 });
  if (!cfg.workspaceId) return NextResponse.json({ error: "Choose a workspace first" }, { status: 409 });
  try { const response = await fetch(`${cfg.root}/v1/notifications/preferences?workspace_id=${encodeURIComponent(cfg.workspaceId)}`, { headers: cfg.headers, cache: "no-store" }); return NextResponse.json(await response.json(), { status: response.status }); }
  catch { return NextResponse.json({ error: "RANI API is unavailable" }, { status: 502 }); }
}
export async function PUT(request: NextRequest) {
  const cfg = await raniApiConfig();
  if (!cfg || cfg.unauthenticated) return NextResponse.json({ error: "Sign in required" }, { status: 401 });
  if (!cfg.workspaceId) return NextResponse.json({ error: "Choose a workspace first" }, { status: 409 });
  try { const body = await request.json(); const response = await fetch(`${cfg.root}/v1/notifications/preferences?workspace_id=${encodeURIComponent(cfg.workspaceId)}`, { method: "PUT", headers: { ...cfg.headers, "Content-Type": "application/json" }, body: JSON.stringify(body), cache: "no-store" }); return NextResponse.json(await response.json(), { status: response.status }); }
  catch { return NextResponse.json({ error: "RANI API is unavailable" }, { status: 502 }); }
}
