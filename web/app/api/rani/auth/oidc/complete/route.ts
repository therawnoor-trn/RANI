import { NextRequest, NextResponse } from "next/server";

export const dynamic = "force-dynamic";

export async function POST(request: NextRequest) {
  const root = process.env.RANI_API_BASE_URL?.replace(/\/$/, "");
  const apiKey = process.env.RANI_API_KEY;
  if (!root || !apiKey) return NextResponse.json({ error: "RANI API is not configured" }, { status: 503 });
  let trustedApiOrigin: string;
  try { trustedApiOrigin = new URL(root).origin; } catch { return NextResponse.json({ error: "RANI API URL is invalid" }, { status: 503 }); }
  // The OIDC callback page is served by the API and POSTs a one-time token
  // back to this web route. Its Origin is therefore the API origin, not this
  // route's own web origin. Trust only the configured API origin here.
  if (request.headers.get("origin") !== trustedApiOrigin) {
    return NextResponse.json({ error: "Untrusted sign-in handoff origin" }, { status: 403 });
  }
  const contentType = request.headers.get("content-type")?.split(";", 1)[0].trim().toLowerCase();
  if (contentType !== "application/x-www-form-urlencoded") {
    return NextResponse.json({ error: "Invalid sign-in handoff format" }, { status: 415 });
  }
  const reader = request.body?.getReader();
  if (!reader) return NextResponse.json({ error: "Missing sign-in handoff" }, { status: 400 });
  const chunks: Uint8Array[] = [];
  let total = 0;
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    total += value.byteLength;
    if (total > 8192) {
      await reader.cancel();
      return NextResponse.json({ error: "Sign-in handoff is too large" }, { status: 413 });
    }
    chunks.push(value);
  }
  const body = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) { body.set(chunk, offset); offset += chunk.byteLength; }
  let params: URLSearchParams;
  try {
    params = new URLSearchParams(new TextDecoder("utf-8", { fatal: true }).decode(body));
  } catch {
    return NextResponse.json({ error: "Invalid sign-in handoff encoding" }, { status: 400 });
  }
  const tokens = params.getAll("session_token");
  if (params.size !== 1 || tokens.length !== 1) {
    return NextResponse.json({ error: "Invalid sign-in handoff fields" }, { status: 400 });
  }
  const token = tokens[0];
  if (!token || token.length > 512 || !/^[A-Za-z0-9_-]+$/.test(token)) return NextResponse.json({ error: "Invalid sign-in handoff" }, { status: 400 });
  try {
    const verified = await fetch(`${root}/v1/auth/session`, { headers: { "X-API-Key": apiKey, Authorization: `Bearer ${token}` }, cache: "no-store" });
    if (!verified.ok) return NextResponse.json({ error: "Sign-in session could not be verified" }, { status: 401 });
    const data = await verified.json() as { expires_at?: string };
    const expires = data.expires_at ? new Date(data.expires_at) : null;
    const maxAge = expires && Number.isFinite(expires.getTime()) ? Math.max(0, Math.floor((expires.getTime() - Date.now()) / 1000)) : 0;
    if (!maxAge) return NextResponse.json({ error: "Sign-in session has expired" }, { status: 401 });
    const response = NextResponse.redirect(new URL("/", request.nextUrl.origin), 303);
    response.cookies.set("rani_session", token, { httpOnly: true, secure: process.env.NODE_ENV === "production", sameSite: "lax", path: "/", maxAge });
    response.headers.set("Cache-Control", "no-store");
    response.headers.set("Referrer-Policy", "no-referrer");
    return response;
  } catch { return NextResponse.json({ error: "Could not verify sign-in with RANI" }, { status: 502 }); }
}
