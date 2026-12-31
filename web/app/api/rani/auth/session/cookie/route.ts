import { NextRequest, NextResponse } from "next/server";
import { hasSameOrigin } from "@/lib/request-security";

export const dynamic = "force-dynamic";

export async function POST(request: NextRequest) {
  if (!hasSameOrigin(request)) return NextResponse.json({ error: "Cross-origin session requests are not allowed" }, { status: 403 });
  const root = process.env.RANI_API_BASE_URL?.replace(/\/$/, "");
  const apiKey = process.env.RANI_API_KEY;
  if (!root || !apiKey) return NextResponse.json({ error: "RANI API is not configured" }, { status: 503 });
  const authorization = request.headers.get("authorization");
  if (!authorization?.toLowerCase().startsWith("bearer ")) return NextResponse.json({ error: "A verified session token is required" }, { status: 401 });
  try {
    const verify = await fetch(`${root}/v1/auth/session`, { headers: { "X-API-Key": apiKey, Authorization: authorization }, cache: "no-store" });
    if (!verify.ok) return NextResponse.json({ error: "Invalid or expired session" }, { status: verify.status });
    const session = await verify.json() as { expires_at?: string };
    const expires = session.expires_at ? new Date(session.expires_at) : null;
    const maxAge = expires && Number.isFinite(expires.getTime()) ? Math.max(0, Math.floor((expires.getTime() - Date.now()) / 1000)) : 0;
    if (!maxAge) return NextResponse.json({ error: "Session expiry is invalid" }, { status: 401 });
    const response = new NextResponse(null, { status: 204 });
    response.cookies.set("rani_session", authorization.slice(7).trim(), {
      httpOnly: true, secure: process.env.NODE_ENV === "production", sameSite: "lax", path: "/", maxAge,
    });
    return response;
  } catch { return NextResponse.json({ error: "Could not reach the RANI API" }, { status: 502 }); }
}
