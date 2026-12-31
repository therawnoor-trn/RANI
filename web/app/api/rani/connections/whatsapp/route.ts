import { NextRequest, NextResponse } from "next/server";
import { raniApiConfig } from "@/lib/rani-api";
import { hasSameOrigin } from "@/lib/request-security";
export const dynamic = "force-dynamic";
export async function POST(request: NextRequest) {
 const cfg = await raniApiConfig();
 if (!cfg) return NextResponse.json({error:"RANI API is not configured"},{status:503});
 if (cfg.unauthenticated) return NextResponse.json({error:"Sign in required"},{status:401});
 if (!hasSameOrigin(request)) return NextResponse.json({error:"Cross-origin request rejected"},{status:403});
 if (!cfg.workspaceId) return NextResponse.json({error:"Choose a workspace first"},{status:409});
 let body: Record<string, unknown>; try { body = await request.json(); } catch { return NextResponse.json({error:"Invalid request"},{status:400}); }
 try { const response = await fetch(`${cfg.root}/v1/connections/whatsapp`, {method:"POST",headers:cfg.headers,body:JSON.stringify({...body,workspace_id:cfg.workspaceId}),cache:"no-store"}); return NextResponse.json(await response.json(),{status:response.status}); }
 catch { return NextResponse.json({error:"Could not connect whatsapp"},{status:502}); }
}
