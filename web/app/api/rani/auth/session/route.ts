import { cookies } from "next/headers";
import { NextRequest, NextResponse } from "next/server";
import { hasSameOrigin } from "@/lib/request-security";

export const dynamic = "force-dynamic";

function apiConfig() {
  const root = process.env.RANI_API_BASE_URL?.replace(/\/$/, "");
  const apiKey = process.env.RANI_API_KEY;
  return root && apiKey ? { root, apiKey } : null;
}

export async function GET() {
  const cfg = apiConfig();
  if (!cfg) return NextResponse.json({ error: "RANI API is not configured" }, { status: 503 });
  const token = (await cookies()).get("rani_session")?.value;
  if (!token) return NextResponse.json({ authenticated: false }, { status: 401 });
  try {
    const response = await fetch(`${cfg.root}/v1/auth/session`, {
      headers: { "X-API-Key": cfg.apiKey, "X-RANI-Session": token }, cache: "no-store",
    });
    return NextResponse.json(await response.json(), { status: response.status });
  } catch { return NextResponse.json({ error: "Could not reach the RANI API" }, { status: 502 }); }
}

export async function DELETE(request: NextRequest) {
  if (!hasSameOrigin(request)) return NextResponse.json({ error: "Cross-origin session requests are not allowed" }, { status: 403 });
  const cfg = apiConfig();
  if (!cfg) return NextResponse.json({ error: "RANI API is not configured" }, { status: 503 });
  const jar = await cookies();
  const token = jar.get("rani_session")?.value;
  if (!token) return NextResponse.json({ authenticated: false }, { status: 401 });
  try {
    const response = await fetch(`${cfg.root}/v1/auth/session`, {
      method: "DELETE", headers: { "X-API-Key": cfg.apiKey, "X-RANI-Session": token, Origin: request.headers.get("origin") ?? "" }, cache: "no-store",
    });
    if (!response.ok) return NextResponse.json(await response.json(), { status: response.status });
    const result = new NextResponse(null, { status: 204 });
    result.cookies.set("rani_session", "", { httpOnly: true, secure: process.env.NODE_ENV === "production", sameSite: "lax", path: "/", maxAge: 0 });
    return result;
  } catch { return NextResponse.json({ error: "Could not reach the RANI API" }, { status: 502 }); }
}
