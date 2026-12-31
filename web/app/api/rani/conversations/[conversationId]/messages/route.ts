import { NextRequest, NextResponse } from "next/server";
import { raniApiConfig } from "@/lib/rani-api";
export const dynamic = "force-dynamic";

export async function GET(_request: NextRequest, context: { params: Promise<{ conversationId: string }> }) {
  const { conversationId } = await context.params;
  const cfg = await raniApiConfig();
  if (!cfg) return NextResponse.json({ error: "RANI API is not configured" }, { status: 503 });
  if (cfg.unauthenticated) return NextResponse.json({ error: "Authentication required" }, { status: 401 });
  const url = `${cfg.root}/v1/connections/conversations/${encodeURIComponent(conversationId)}/messages?workspace_id=${encodeURIComponent(cfg.workspaceId)}&limit=200`;
  try {
    const response = await fetch(url, { headers: cfg.headers, cache: "no-store" });
    return NextResponse.json(await response.json(), { status: response.status });
  } catch { return NextResponse.json({ error: "Could not reach the RANI API" }, { status: 502 }); }
}
