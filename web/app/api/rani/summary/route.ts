import { NextResponse } from "next/server";
import { raniApiConfig } from "@/lib/rani-api";
export const dynamic = "force-dynamic";

export async function GET() {
  const cfg = await raniApiConfig();
  if (!cfg) return NextResponse.json({ mode: "preview", reason: "RANI API environment is not configured" });
  if (cfg.unauthenticated) return NextResponse.json({ mode: "unauthenticated", reason: "Sign in to load your RANI workspace" }, { status: 401 });
  if (!cfg.workspaceId) return NextResponse.json({ mode: "unavailable", reason: "Choose one of your workspaces to continue." }, { status: 409 });
  try {
    const [accountsRes, conversationsRes, approvalsRes] = await Promise.all([
      fetch(`${cfg.root}/v1/connections?workspace_id=${encodeURIComponent(cfg.workspaceId)}`, { headers: cfg.headers, cache: "no-store" }),
      fetch(`${cfg.root}/v1/connections/conversations?workspace_id=${encodeURIComponent(cfg.workspaceId)}&limit=100`, { headers: cfg.headers, cache: "no-store" }),
      fetch(`${cfg.root}/v1/approvals?workspace_id=${encodeURIComponent(cfg.workspaceId)}`, { headers: cfg.headers, cache: "no-store" }),
    ]);
    if (![accountsRes, conversationsRes, approvalsRes].every((r) => r.ok)) return NextResponse.json({ mode: "unavailable", reason: "The configured RANI API did not return all workspace resources" }, { status: 502 });
    const [accounts, conversations, approvals] = await Promise.all([accountsRes.json(), conversationsRes.json(), approvalsRes.json()]);
    return NextResponse.json({ mode: "live", accounts, conversations, approvals });
  } catch { return NextResponse.json({ mode: "unavailable", reason: "Could not reach the configured RANI API" }, { status: 502 }); }
}
