import { cookies } from "next/headers";

export async function raniApiConfig() {
  const baseUrl = process.env.RANI_API_BASE_URL;
  const apiKey = process.env.RANI_API_KEY;
  const jar = await cookies();
  const session = jar.get("rani_session")?.value;
  const workspaceId = jar.get("rani_workspace")?.value || "";
  if (!baseUrl || !apiKey) return null;
  if (!session) return { unauthenticated: true as const };
  return {
    unauthenticated: false as const,
    root: baseUrl.replace(/\/$/, ""),
    workspaceId,
    headers: { "X-API-Key": apiKey, "X-RANI-Session": session, "Content-Type": "application/json" },
  };
}
