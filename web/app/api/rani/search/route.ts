import { NextRequest, NextResponse } from "next/server";
import { raniApiConfig } from "@/lib/rani-api";
export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  const cfg = await raniApiConfig();
  if (!cfg) return NextResponse.json({ error: "RANI API is not configured" }, { status: 503 });
  if (cfg.unauthenticated) return NextResponse.json({ error: "Sign in required" }, { status: 401 });
  if (!cfg.workspaceId) return NextResponse.json({ error: "Choose a workspace first" }, { status: 409 });

  const incoming = request.nextUrl.searchParams;
  const q = incoming.get("q")?.trim() ?? "";
  if (q.length < 2 || q.length > 200) {
    return NextResponse.json({ error: "Search must be between 2 and 200 characters" }, { status: 422 });
  }

  const params = new URLSearchParams({ workspace_id: cfg.workspaceId, q, limit: "50" });
  for (const key of ["provider", "direction", "after", "before"] as const) {
    const value = incoming.get(key)?.trim();
    if (value) params.set(key, value);
  }

  try {
    const response = await fetch(`${cfg.root}/v1/messages/search?${params.toString()}`, {
      headers: cfg.headers,
      cache: "no-store",
    });
    const data = await response.json();
    if (!response.ok) return NextResponse.json(data, { status: response.status });

    // Keep the existing inbox result contract while sourcing matches from the
    // normalized, workspace-scoped message index.
    const items = Array.isArray(data?.items) ? data.items : [];
    return NextResponse.json(items.map((item: Record<string, unknown>) => ({
      message_id: item.id,
      conversation_id: item.conversation_id,
      provider: item.provider,
      participant_name: item.participant_name,
      participant_id: item.participant_id,
      body: item.body,
      direction: item.direction,
      timestamp: item.timestamp,
      subject: item.provider === "gmail" ? item.thread_id : undefined,
    })));
  } catch {
    return NextResponse.json({ error: "Could not reach the RANI API" }, { status: 502 });
  }
}
