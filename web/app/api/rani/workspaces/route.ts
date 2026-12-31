import { cookies } from "next/headers";
import { NextRequest, NextResponse } from "next/server";
import { raniApiConfig } from "@/lib/rani-api";
import { hasSameOrigin } from "@/lib/request-security";
export const dynamic = "force-dynamic";

export async function GET() {
  const cfg = await raniApiConfig();
  if (!cfg) return NextResponse.json({ error: "RANI API is not configured" }, { status: 503 });
  if (cfg.unauthenticated) return NextResponse.json({ error: "Sign in required" }, { status: 401 });
  try {
    const response = await fetch(`${cfg.root}/v1/workspaces`, { headers: cfg.headers, cache: "no-store" });
    const data = await response.json();
    return NextResponse.json(data, { status: response.status });
  } catch { return NextResponse.json({ error: "Could not load workspaces" }, { status: 502 }); }
}

export async function POST(request: NextRequest) {
  const cfg = await raniApiConfig();
  if (!cfg) return NextResponse.json({ error: "RANI API is not configured" }, { status: 503 });
  if (cfg.unauthenticated) return NextResponse.json({ error: "Sign in required" }, { status: 401 });
  if (!hasSameOrigin(request)) return NextResponse.json({ error: "Cross-origin request rejected" }, { status: 403 });
  let workspaceId = "";
  try { workspaceId = String((await request.json()).workspace_id || ""); } catch { return NextResponse.json({ error: "Invalid request" }, { status: 400 }); }
  if (!workspaceId || workspaceId.length > 64) return NextResponse.json({ error: "Invalid workspace" }, { status: 400 });
  try {
    const response = await fetch(`${cfg.root}/v1/workspaces`, { headers: cfg.headers, cache: "no-store" });
    if (!response.ok) return NextResponse.json({ error: "Could not verify workspace membership" }, { status: 502 });
    const workspaces = await response.json();
    if (!Array.isArray(workspaces) || !workspaces.some((item: { id?: string }) => item.id === workspaceId)) return NextResponse.json({ error: "You are not a member of this workspace" }, { status: 403 });
    const jar = await cookies();
    jar.set("rani_workspace", workspaceId, { httpOnly: true, secure: process.env.NODE_ENV === "production", sameSite: "lax", path: "/", maxAge: 60 * 60 * 24 * 30 });
    return NextResponse.json({ selected: true });
  } catch { return NextResponse.json({ error: "Could not reach the RANI API" }, { status: 502 }); }
}
