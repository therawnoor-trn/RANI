import { NextRequest, NextResponse } from "next/server";
import { hasSameOrigin, trustedClientIpHeader } from "@/lib/request-security";
export const dynamic = "force-dynamic";
export async function POST(request: NextRequest) {
  if (!hasSameOrigin(request)) return NextResponse.json({ error: "Cross-origin sign-in rejected" }, { status: 403 });
  const root = process.env.RANI_API_BASE_URL?.replace(/\/$/, "");
  const apiKey = process.env.RANI_API_KEY;
  if (!root || !apiKey) return NextResponse.json({ error: "RANI API is not configured" }, { status: 503 });
  let body: { email?: string; password?: string };
  try { body = await request.json(); } catch { return NextResponse.json({ error: "Invalid request" }, { status: 400 }); }
  if (typeof body.email !== "string" || typeof body.password !== "string" || body.email.length > 320 || body.password.length > 1024) return NextResponse.json({ error: "Enter your email and password" }, { status: 422 });
  try {
    const login = await fetch(`${root}/v1/auth/login`, { method: "POST", headers: { "X-API-Key": apiKey, "Content-Type": "application/json", ...trustedClientIpHeader(request) }, body: JSON.stringify(body), cache: "no-store" });
    const data = await login.json();
    if (!login.ok) return NextResponse.json({ error: data.detail || "Sign-in failed" }, { status: login.status });
    if (typeof data.session_token !== "string" || typeof data.expires_at !== "string") return NextResponse.json({ error: "Invalid sign-in response" }, { status: 502 });
    const expires = new Date(data.expires_at);
    const maxAge = Math.floor((expires.getTime() - Date.now()) / 1000);
    if (!Number.isFinite(maxAge) || maxAge <= 0) return NextResponse.json({ error: "Sign-in session expired" }, { status: 502 });
    const verify = await fetch(`${root}/v1/auth/session`, { headers: { "X-API-Key": apiKey, "X-RANI-Session": data.session_token }, cache: "no-store" });
    if (!verify.ok) return NextResponse.json({ error: "Could not verify RANI session" }, { status: 502 });
    const response = NextResponse.json({ authenticated: true, user: data.user });
    response.cookies.set("rani_session", data.session_token, { httpOnly: true, secure: process.env.NODE_ENV === "production", sameSite: "lax", path: "/", maxAge });
    response.headers.set("Cache-Control", "no-store");
    return response;
  } catch { return NextResponse.json({ error: "Could not reach the RANI API" }, { status: 502 }); }
}
