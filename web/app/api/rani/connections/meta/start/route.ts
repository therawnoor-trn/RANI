import { NextRequest, NextResponse } from "next/server";
import { raniApiConfig } from "@/lib/rani-api";
import { hasSameOrigin } from "@/lib/request-security";
export const dynamic = "force-dynamic";
export async function POST(request: NextRequest) {
  const c = await raniApiConfig();
  if (!c) return NextResponse.json({ error: "RANI API is not configured" }, { status: 503 });
  if (c.unauthenticated) return NextResponse.json({ error: "Sign in required" }, { status: 401 });
  if (!hasSameOrigin(request)) return NextResponse.json({ error: "Cross-origin request rejected" }, { status: 403 });
  if (!c.workspaceId) return NextResponse.json({ error: "Choose a workspace first" }, { status: 409 });
  const body = await request.json().catch(() => ({}));
  const provider = body.provider === "instagram_messaging" ? "instagram_messaging" : "facebook_messenger";
  try {
    const r = await fetch(`${c.root}/v1/connections/meta/start?workspace_id=${encodeURIComponent(c.workspaceId)}&provider=${provider}`, { headers: c.headers, cache: "no-store" });
    return NextResponse.json(await r.json(), { status: r.status });
  } catch { return NextResponse.json({ error: "Could not start Meta authorization" }, { status: 502 }); }
}
