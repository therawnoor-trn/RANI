import { NextRequest, NextResponse } from "next/server";
import { raniApiConfig } from "@/lib/rani-api";
export const dynamic = "force-dynamic";
export async function GET(request: NextRequest) {
  const cfg = await raniApiConfig();
  if (!cfg) return NextResponse.json({ mode: "preview", items: [], unread_count: 0 });
  if (cfg.unauthenticated) return NextResponse.json({ error: "Sign in to view notifications" }, { status: 401 });
  if (!cfg.workspaceId) return NextResponse.json({ error: "Choose a workspace first" }, { status: 409 });
  try {
    const unread = request.nextUrl.searchParams.get("unread_only") === "true";
    const response = await fetch(`${cfg.root}/v1/notifications?workspace_id=${encodeURIComponent(cfg.workspaceId)}&unread_only=${unread}&limit=100`, { headers: cfg.headers, cache: "no-store" });
    const data = await response.json();
    if (!response.ok) return NextResponse.json({ error: "Could not load notifications" }, { status: response.status });
    return NextResponse.json({ mode: "live", ...data });
  } catch { return NextResponse.json({ error: "RANI API is unavailable" }, { status: 502 }); }
}
