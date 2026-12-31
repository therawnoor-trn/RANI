import { NextRequest, NextResponse } from "next/server";
import { raniApiConfig } from "@/lib/rani-api";
export const dynamic = "force-dynamic";
export async function POST(_request: NextRequest, context: { params: Promise<{ notificationId: string }> }) {
  const cfg = await raniApiConfig();
  if (!cfg || cfg.unauthenticated) return NextResponse.json({ error: "Sign in required" }, { status: 401 });
  if (!cfg.workspaceId) return NextResponse.json({ error: "Choose a workspace first" }, { status: 409 });
  const { notificationId } = await context.params;
  try {
    const response = await fetch(`${cfg.root}/v1/notifications/${encodeURIComponent(notificationId)}/read?workspace_id=${encodeURIComponent(cfg.workspaceId)}`, { method: "POST", headers: cfg.headers, cache: "no-store" });
    const data = await response.json();
    return NextResponse.json(data, { status: response.status });
  } catch { return NextResponse.json({ error: "RANI API is unavailable" }, { status: 502 }); }
}
