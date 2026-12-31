import { NextRequest, NextResponse } from "next/server";
import { raniApiConfig } from "@/lib/rani-api";
import { hasSameOrigin } from "@/lib/request-security";
export const dynamic = "force-dynamic";
export async function DELETE(request: NextRequest, context: { params: Promise<{ accountId: string }> }) {
 const cfg=await raniApiConfig(); if(!cfg)return NextResponse.json({error:"RANI API is not configured"},{status:503});
 if(cfg.unauthenticated)return NextResponse.json({error:"Sign in required"},{status:401}); if(!hasSameOrigin(request))return NextResponse.json({error:"Cross-origin request rejected"},{status:403}); if(!cfg.workspaceId)return NextResponse.json({error:"Choose a workspace first"},{status:409});
 const {accountId}=await context.params; try {const r=await fetch(`${cfg.root}/v1/connections/${encodeURIComponent(accountId)}?workspace_id=${encodeURIComponent(cfg.workspaceId)}`,{method:"DELETE",headers:cfg.headers,cache:"no-store"});return NextResponse.json(await r.json(),{status:r.status});}catch{return NextResponse.json({error:"Could not disconnect account"},{status:502});}
}
