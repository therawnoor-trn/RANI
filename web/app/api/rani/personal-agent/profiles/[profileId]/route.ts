import { NextRequest, NextResponse } from "next/server";
import { raniApiConfig } from "@/lib/rani-api";
import { hasSameOrigin } from "@/lib/request-security";
export const dynamic = "force-dynamic";

export async function PUT(request: NextRequest, context: { params: Promise<{ profileId: string }> }) {
  if (!hasSameOrigin(request)) return NextResponse.json({ error: "Cross-origin request rejected" }, { status: 403 });
  const { profileId } = await context.params;
  const cfg = await raniApiConfig();
  if (!cfg) return NextResponse.json({ error: "RANI API is not configured" }, { status: 503 });
  if (cfg.unauthenticated) return NextResponse.json({ error: "Authentication required" }, { status: 401 });
  try {
    const url = `${cfg.root}/v1/workspaces/${encodeURIComponent(cfg.workspaceId)}/personal-agent/profiles/${encodeURIComponent(profileId)}`;
    const response = await fetch(url, { method: "PUT", headers: cfg.headers, body: JSON.stringify(await request.json()), cache: "no-store" });
    const data = response.status === 204 ? null : await response.json();
    return NextResponse.json(data, { status: response.status });
  } catch { return NextResponse.json({ error: "Could not reach the RANI API" }, { status: 502 }); }
}

export async function DELETE(request: NextRequest, context: { params: Promise<{ profileId: string }> }) {
  if (!hasSameOrigin(request)) return NextResponse.json({ error: "Cross-origin request rejected" }, { status: 403 });
  const { profileId } = await context.params;
  const cfg = await raniApiConfig();
  if (!cfg) return NextResponse.json({ error: "RANI API is not configured" }, { status: 503 });
  if (cfg.unauthenticated) return NextResponse.json({ error: "Authentication required" }, { status: 401 });
  try {
    const url = `${cfg.root}/v1/workspaces/${encodeURIComponent(cfg.workspaceId)}/personal-agent/profiles/${encodeURIComponent(profileId)}`;
    const response = await fetch(url, { method: "DELETE", headers: cfg.headers, cache: "no-store" });
    return new NextResponse(null, { status: response.status });
  } catch { return NextResponse.json({ error: "Could not reach the RANI API" }, { status: 502 }); }
}
