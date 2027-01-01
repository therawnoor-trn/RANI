import { NextRequest, NextResponse } from "next/server";
import { hasSameOrigin, trustedClientIpHeader } from "@/lib/request-security";
export const dynamic = "force-dynamic";
export async function POST(request: NextRequest) {
  if (!hasSameOrigin(request)) return NextResponse.json({ error: "Cross-origin request rejected" }, { status: 403 });
  const root = process.env.RANI_API_BASE_URL?.replace(/\/$/, "");
  const apiKey = process.env.RANI_API_KEY;
  if (!root || !apiKey) return NextResponse.json({ error: "RANI API is not configured" }, { status: 503 });
  let body: unknown;
  try { body = await request.json(); } catch { return NextResponse.json({ error: "Invalid request" }, { status: 400 }); }
  try {
    const upstream = await fetch(`${root}/v1/auth/register`, {
      method: "POST", headers: { "X-API-Key": apiKey, "Content-Type": "application/json", ...trustedClientIpHeader(request) },
      body: JSON.stringify(body), cache: "no-store",
    });
    const data = await upstream.json();
    if (!upstream.ok) return NextResponse.json({ error: data.detail || data.message || "Account creation failed" }, { status: upstream.status });
    const response = NextResponse.json({ authenticated: false, user: data.user, message: data.message }, { status: upstream.status });
    response.cookies.set("rani_session", "", {
      httpOnly: true, secure: process.env.NODE_ENV === "production", sameSite: "lax", path: "/", maxAge: 0,
    });
    response.headers.set("Cache-Control", "no-store");
    return response;
  } catch { return NextResponse.json({ error: "Could not reach the RANI API" }, { status: 502 }); }
}
