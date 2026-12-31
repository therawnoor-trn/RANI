import { NextRequest, NextResponse } from "next/server";
import { raniApiConfig } from "@/lib/rani-api";
import { hasSameOrigin } from "@/lib/request-security";
export const dynamic = "force-dynamic";

export async function POST(request: NextRequest, context: { params: Promise<{ approvalId: string }> }) {
  const cfg = await raniApiConfig();
  if (!cfg) return NextResponse.json({ error: "RANI API is not configured" }, { status: 503 });
  if (cfg.unauthenticated) return NextResponse.json({ error: "Sign in required" }, { status: 401 });
  if (!hasSameOrigin(request)) return NextResponse.json({ error: "Cross-origin request rejected" }, { status: 403 });
  if (!cfg.workspaceId) return NextResponse.json({ error: "Choose a workspace first" }, { status: 409 });
  const body = await request.json().catch(() => ({}));
  if (body.decision !== "approve" && body.decision !== "reject") return NextResponse.json({ error: "Decision must be approve or reject" }, { status: 422 });
  const { approvalId } = await context.params;
  try {
    const url = `${cfg.root}/v1/approvals/${encodeURIComponent(approvalId)}/decision?workspace_id=${encodeURIComponent(cfg.workspaceId)}&decision=${body.decision}`;
    const response = await fetch(url, { method: "POST", headers: cfg.headers, cache: "no-store" });
    return NextResponse.json(await response.json(), { status: response.status });
  } catch { return NextResponse.json({ error: "Could not submit approval decision" }, { status: 502 }); }
}
