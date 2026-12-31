import { NextRequest, NextResponse } from "next/server";
import { raniApiConfig } from "@/lib/rani-api";
import { hasSameOrigin } from "@/lib/request-security";
export const dynamic = "force-dynamic";

export async function GET() {
  const cfg = await raniApiConfig();
  if (!cfg) return NextResponse.json({ error: "RANI API is not configured" }, { status: 503 });
  if (cfg.unauthenticated) return NextResponse.json({ error: "Authentication required" }, { status: 401 });
  try {
    const response = await fetch(`${cfg.root}/v1/workspaces/${encodeURIComponent(cfg.workspaceId)}/personal-agent/profiles`, { headers: cfg.headers, cache: "no-store" });
    return NextResponse.json(await response.json(), { status: response.status });
  } catch { return NextResponse.json({ error: "Could not reach the RANI API" }, { status: 502 }); }
}

export async function POST(request: NextRequest) {
  if (!hasSameOrigin(request)) return NextResponse.json({ error: "Cross-origin request rejected" }, { status: 403 });
  const cfg = await raniApiConfig();
  if (!cfg) return NextResponse.json({ error: "RANI API is not configured" }, { status: 503 });
  if (cfg.unauthenticated) return NextResponse.json({ error: "Authentication required" }, { status: 401 });
  try {
    const response = await fetch(`${cfg.root}/v1/workspaces/${encodeURIComponent(cfg.workspaceId)}/personal-agent/profiles`, { method: "POST", headers: cfg.headers, body: JSON.stringify(await request.json()), cache: "no-store" });
    const data = response.status === 204 ? null : await response.json();
    return NextResponse.json(data, { status: response.status });
  } catch { return NextResponse.json({ error: "Could not reach the RANI API" }, { status: 502 }); }
}
