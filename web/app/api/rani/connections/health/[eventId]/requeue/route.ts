import { NextResponse } from "next/server";
import { raniApiConfig } from "@/lib/rani-api";
import { hasSameOrigin } from "@/lib/request-security";
export const dynamic = "force-dynamic";
export async function POST(request: Request, context: { params: Promise<{ eventId: string }> }) {
  if (!hasSameOrigin(request)) return NextResponse.json({ error: "Invalid request origin" }, { status: 403 });
  const cfg = await raniApiConfig();
  if (!cfg) return NextResponse.json({ error: "RANI API is not configured" }, { status: 503 });
  if (cfg.unauthenticated) return NextResponse.json({ error: "Sign in required" }, { status: 401 });
  if (!cfg.workspaceId) return NextResponse.json({ error: "Choose a workspace first" }, { status: 409 });
  const { eventId } = await context.params;
  try {
    const response = await fetch(`${cfg.root}/v1/connections/webhook-queue/${encodeURIComponent(eventId)}/requeue?workspace_id=${encodeURIComponent(cfg.workspaceId)}`, { method: "POST", headers: cfg.headers, cache: "no-store" });
    return NextResponse.json(await response.json(), { status: response.status });
  } catch { return NextResponse.json({ error: "Could not requeue webhook event" }, { status: 502 }); }
}
