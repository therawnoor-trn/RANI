import { NextRequest } from "next/server";

/** Require browser mutations to originate from this exact web origin.
 *  Missing Origin is rejected as well: these routes are browser-facing and
 *  should not accept ambiguous cross-site cookie-authenticated requests.
 */
export function hasSameOrigin(request: NextRequest): boolean {
  const origin = request.headers.get("origin");
  return Boolean(origin && origin === request.nextUrl.origin);
}
