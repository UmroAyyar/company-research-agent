import type { ResearchReport } from "@/lib/types";

export const backendApiBasePath = "/backend-api";
export const researchApiBaseUrl = (
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000"
).replace(/\/+$/, "");

interface ResearchCompanyInput {
  targetUrl: string;
  sellerOffering: string;
  signal?: AbortSignal;
}

function errorMessageFromPayload(payload: unknown, fallback: string): string {
  if (!payload || typeof payload !== "object" || !("detail" in payload)) return fallback;

  const detail = payload.detail;
  if (typeof detail === "string") return detail;

  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) =>
        item && typeof item === "object" && "msg" in item && typeof item.msg === "string"
          ? item.msg
          : null,
      )
      .filter((message): message is string => Boolean(message));
    if (messages.length > 0) return messages.join(" ");
  }

  return fallback;
}

export async function researchCompany({
  targetUrl,
  sellerOffering,
  signal,
}: ResearchCompanyInput): Promise<ResearchReport> {
  const response = await fetch(`${researchApiBaseUrl}/research`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ target_url: targetUrl, seller_offering: sellerOffering }),
    signal,
  });

  if (!response.ok) {
    const fallback = `Research request failed (${response.status}). Please try again.`;
    let payload: unknown;

    try {
      payload = await response.json();
    } catch {
      throw new Error(fallback);
    }

    throw new Error(errorMessageFromPayload(payload, fallback));
  }

  return (await response.json()) as ResearchReport;
}
