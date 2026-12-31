/** Require browser mutations to originate from this exact web origin.
 * Missing Origin is rejected: browser-facing cookie-authenticated routes
 * must not accept ambiguous cross-site requests.
 */
export function hasSameOrigin(request: Request): boolean {
  const origin = request.headers.get("origin");
  return Boolean(origin && origin === new URL(request.url).origin);
}
