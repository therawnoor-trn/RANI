/** Require browser mutations to originate from this exact public web origin.
 * Railway and other reverse proxies may expose an internal request URL to the
 * application. Prefer the proxy's forwarded public host/protocol, then the
 * Host header, and only fall back to request.url. Never trust Origin alone.
 */
export function hasSameOrigin(request: Request): boolean {
  const origin = request.headers.get("origin");
  if (!origin || origin === "null") return false;

  try {
    const forwardedHost = request.headers.get("x-forwarded-host")?.split(",")[0]?.trim();
    const host = forwardedHost || request.headers.get("host")?.trim();
    const forwardedProto = request.headers.get("x-forwarded-proto")?.split(",")[0]?.trim();
    const protocol = forwardedProto || new URL(request.url).protocol.replace(/:$/, "");

    if (!host || (protocol !== "https" && protocol !== "http")) return false;
    const expectedOrigin = new URL(`${protocol}://${host}`).origin;
    return new URL(origin).origin === expectedOrigin;
  } catch {
    return false;
  }
}


/** Forward Railway's edge-sanitized client IP to the API over the authenticated server-to-server request. */
export function trustedClientIpHeader(request: Request): Record<string, string> {
  const ip = request.headers.get("x-real-ip")?.trim();
  return ip ? { "X-RANI-Client-IP": ip } : {};
}
