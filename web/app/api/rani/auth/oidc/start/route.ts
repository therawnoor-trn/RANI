import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

export async function GET() {
  const root = process.env.RANI_API_BASE_URL?.replace(/\/$/, "");
  if (!root) return NextResponse.json({ error: "RANI API is not configured" }, { status: 503 });
  try {
    const target = new URL("/v1/auth/oidc/start", root);
    const response = NextResponse.redirect(target, 307);
    response.headers.set("Cache-Control", "no-store");
    response.headers.set("Referrer-Policy", "no-referrer");
    return response;
  } catch {
    return NextResponse.json({ error: "RANI API URL is invalid" }, { status: 503 });
  }
}
