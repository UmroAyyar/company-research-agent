import type { FactualItem, InferredItem, ResearchReport, Source } from "@/lib/types";

type SourceMap = Map<string, Source>;

function escapeHtml(value: unknown): string {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function safeExternalUrl(value: string): string | null {
  try {
    const url = new URL(value);
    return url.protocol === "http:" || url.protocol === "https:" ? url.href : null;
  } catch {
    return null;
  }
}

function words(value: string): string {
  return value.replaceAll("_", " ").replace(/\b\w/g, (character) => character.toUpperCase());
}

function citations(sourceIds: string[] | undefined, sources: SourceMap): string {
  if (!sourceIds?.length) return "";

  const uniqueIds = [...new Set(sourceIds)];
  const links = uniqueIds.map((id) => {
    const source = sources.get(id);
    const safeUrl = source ? safeExternalUrl(source.url) : null;
    const title = source?.title ?? `Source ${id} is unavailable`;
    const text = `[${escapeHtml(id)}]`;
    return safeUrl
      ? `<a class="citation" href="${escapeHtml(safeUrl)}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(title)}">${text}</a>`
      : `<span class="citation citation-missing" title="${escapeHtml(title)}">${text}</span>`;
  });

  return `<span class="citations">${links.join("")}</span>`;
}

function fact(item: FactualItem | null | undefined, sources: SourceMap): string {
  if (!item) return "";
  return `<div class="card fact keep-together"><span class="badge fact-badge">Fact</span><p>${escapeHtml(item.text)}${citations(item.source_ids, sources)}</p></div>`;
}

function hypothesis(item: InferredItem | null | undefined, sources: SourceMap): string {
  if (!item) return "";
  return `<div class="card hypothesis keep-together"><span class="badge hypothesis-badge">Hypothesis</span><p class="claim">${escapeHtml(item.text)}${citations(item.supporting_source_ids, sources)}</p><p class="rationale"><strong>Rationale:</strong> ${escapeHtml(item.rationale)}</p></div>`;
}

function empty(): string {
  return '<p class="empty">No supported information was found.</p>';
}

function section(title: string, content: string, description = ""): string {
  return `<section><header class="section-heading"><h2>${escapeHtml(title)}</h2>${description ? `<p>${escapeHtml(description)}</p>` : ""}</header>${content || empty()}</section>`;
}

function titledFacts(title: string, items: FactualItem[] | undefined, sources: SourceMap): string {
  if (!items?.length) return "";
  return `<div class="group"><h3>${escapeHtml(title)}</h3>${items.map((item) => fact(item, sources)).join("")}</div>`;
}

function filenameFor(report: ResearchReport, extension: "html"): string {
  const company = report.company_name
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 80);
  return `${company || "company"}-sales-intelligence-report.${extension}`;
}

export function buildStandaloneReportHtml(report: ResearchReport): string {
  const sources = new Map((report.sources ?? []).map((source) => [source.id, source]));
  const targetUrl = safeExternalUrl(report.target_url);
  const targetLink = targetUrl
    ? `<a href="${escapeHtml(targetUrl)}" target="_blank" rel="noopener noreferrer">${escapeHtml(new URL(targetUrl).hostname.replace(/^www\./, ""))}</a>`
    : escapeHtml(report.target_url);

  const snapshotItems: Array<[string, FactualItem | null | undefined]> = [
    ["Description", report.company_snapshot?.description],
    ["Industry", report.company_snapshot?.industry],
    ["Headquarters", report.company_snapshot?.headquarters],
    ["Business model", report.company_snapshot?.business_model],
    ["Company size", report.company_snapshot?.company_size],
  ];
  const snapshot = `<div class="grid">${snapshotItems
    .filter(([, item]) => Boolean(item))
    .map(([title, item]) => `<div class="group"><h3>${escapeHtml(title)}</h3>${fact(item, sources)}</div>`)
    .join("")}</div>`;

  const whyNow = (report.why_now ?? []).map((item) => `<div class="pair">${fact(item.trigger, sources)}${hypothesis(item.relevance, sources)}</div>`).join("");
  const recentSignals = (report.recent_signals ?? []).map((signal) => `<div class="signal keep-together"><div class="signal-heading"><h3>${escapeHtml(signal.title)}</h3><span>${escapeHtml(words(signal.category))}</span>${signal.date ? `<time>${escapeHtml(signal.date)}</time>` : ""}</div><p>${escapeHtml(signal.detail.text)}${citations(signal.detail.source_ids, sources)}</p></div>`).join("");
  const inferenceList = (items: InferredItem[] | undefined) => items?.map((item) => hypothesis(item, sources)).join("") ?? "";

  const buyingCommittee = (report.buying_committee ?? []).map((member) => `<div class="card hypothesis keep-together"><span class="role">${escapeHtml(words(member.buying_role))}</span><h3>${escapeHtml(member.role)}</h3><p class="claim">${escapeHtml(member.why_they_care.text)}${citations(member.why_they_care.supporting_source_ids, sources)}</p><p class="rationale">${escapeHtml(member.why_they_care.rationale)}</p></div>`).join("");
  const discoveryQuestions = (report.discovery_questions ?? []).map((item, index) => `<li class="question keep-together"><span>${index + 1}</span><div><strong>${escapeHtml(item.question)}</strong><p>${escapeHtml(item.purpose)}</p></div></li>`).join("");
  const conversationAngles = (report.conversation_angles ?? []).map((item) => `<div class="group keep-together"><h3>${escapeHtml(item.topic)}</h3>${hypothesis(item.rationale, sources)}</div>`).join("");

  const whatTheySell = `<div class="columns">${titledFacts("Products and services", report.what_they_sell?.products_and_services, sources)}${titledFacts("Categories", report.what_they_sell?.categories, sources)}</div><div class="group"><h3>Positioning</h3>${fact(report.what_they_sell?.positioning, sources)}</div>`;
  const customers = `<div class="columns">${titledFacts("Target customers", report.icp_and_customers?.target_customers, sources)}${titledFacts("Company sizes", report.icp_and_customers?.company_sizes, sources)}${titledFacts("Industries", report.icp_and_customers?.industries, sources)}${titledFacts("Customer segments", report.icp_and_customers?.customer_segments, sources)}${titledFacts("Customer examples", report.icp_and_customers?.customer_examples, sources)}</div>`;
  const competitors = (report.competitors ?? []).map((competitor) => `<div class="group keep-together"><h3>${escapeHtml(competitor.name)}</h3>${fact(competitor.relevance, sources)}</div>`).join("");
  const technology = (report.technology_signals ?? []).map((signal) => `<div class="group keep-together"><h3>${escapeHtml(signal.technology)}</h3>${fact(signal.context, sources)}</div>`).join("");

  const sourceList = (report.sources ?? []).map((source) => {
    const url = safeExternalUrl(source.url);
    const title = escapeHtml(source.title);
    const linkedTitle = url ? `<a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${title}</a>` : title;
    const shownUrl = url ? `<a class="source-url" href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(url)}</a>` : `<span class="source-url">URL unavailable</span>`;
    return `<li id="source-${escapeHtml(source.id)}" class="source keep-together"><div><span class="source-id">${escapeHtml(source.id)}</span><span class="source-type">${escapeHtml(words(source.source_type))}</span></div><h3>${linkedTitle}</h3>${shownUrl}${source.context ? `<p>${escapeHtml(source.context)}</p>` : ""}</li>`;
  }).join("");

  const sections = [
    section("Company Snapshot", snapshot),
    section("Why Now", whyNow, "Evidence-backed triggers paired with seller-relevant interpretation."),
    section("Recent Signals", recentSignals),
    section("Strategic Priorities", inferenceList(report.strategic_priorities), "Inferences to validate, not verified company statements."),
    section("Likely Pain Points", inferenceList(report.likely_pain_points), "Seller-relevant hypotheses grounded in available evidence."),
    section("Fit Hypotheses", inferenceList(report.fit_hypotheses)),
    section("Buying Committee", buyingCommittee, "Likely roles to investigate; no individual is presented as a verified buyer."),
    section("Likely Objections", inferenceList(report.likely_objections)),
    section("Discovery Questions", discoveryQuestions ? `<ol class="questions">${discoveryQuestions}</ol>` : ""),
    section("Conversation Angles", conversationAngles),
    section("What They Sell", whatTheySell),
    section("ICP and Customers", customers),
    section("Competitors", competitors),
    section("Technology Signals", technology),
    section("Sources", sourceList ? `<ol class="sources">${sourceList}</ol>` : "", `${report.sources?.length ?? 0} sources were made available for this report.`),
  ].join("");

  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>${escapeHtml(report.company_name)} — Sales Intelligence Report</title>
<style>
  :root{color-scheme:light;--ink:#0f172a;--muted:#64748b;--line:#e2e8f0;--blue:#1d4ed8;--paper:#fff;--wash:#f8fafc;--fact:#ecfdf5;--fact-ink:#065f46;--hyp:#fffbeb;--hyp-line:#fde68a;--hyp-ink:#78350f}*{box-sizing:border-box}html{background:var(--wash)}body{margin:0;color:var(--ink);background:var(--wash);font-family:Inter,ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;line-height:1.55}.report{width:min(920px,calc(100% - 40px));margin:40px auto 80px}.cover{padding:42px;border-radius:18px;background:#0f172a;color:#fff}.eyebrow,.context-label{margin:0;color:#93c5fd;font-size:12px;font-weight:800;letter-spacing:.16em;text-transform:uppercase}.cover h1{margin:8px 0 2px;font-size:38px;line-height:1.15}.cover>a{color:#cbd5e1}.context{margin-top:26px;padding-top:20px;border-top:1px solid #334155}.context-label{color:#94a3b8}.context p:last-child{margin:6px 0 0;color:#e2e8f0;font-size:14px}.legend{display:flex;gap:18px;margin:20px 2px 8px;color:var(--muted);font-size:12px}.legend span{display:inline-flex;align-items:center;gap:6px}.legend i{width:9px;height:9px;border-radius:50%;background:#10b981}.legend span:last-child i{background:#f59e0b}section{margin-top:22px;padding:28px;border:1px solid var(--line);border-radius:16px;background:var(--paper);box-shadow:0 1px 2px rgba(15,23,42,.04)}.section-heading{margin-bottom:18px;padding-bottom:14px;border-bottom:1px solid #f1f5f9}.section-heading h2{margin:0;font-size:22px;line-height:1.25}.section-heading p{margin:5px 0 0;color:var(--muted);font-size:13px}.grid,.columns,.pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.group{margin-bottom:16px}.group:last-child{margin-bottom:0}h3{margin:0 0 8px;font-size:14px}.card,.signal,.question,.source{padding:15px;border:1px solid var(--line);border-radius:11px;background:#fff}.card{margin-bottom:10px}.card p,.signal p,.source p{margin:8px 0 0;color:#334155;font-size:13px}.badge,.role,.source-id,.source-type{display:inline-block;padding:3px 7px;border-radius:5px;font-size:10px;font-weight:800;letter-spacing:.06em;text-transform:uppercase}.fact-badge{color:var(--fact-ink);background:var(--fact)}.hypothesis{border-color:var(--hyp-line);background:var(--hyp)}.hypothesis-badge,.role{color:var(--hyp-ink);background:#fef3c7}.hypothesis .claim{color:var(--ink);font-size:14px;font-weight:600}.hypothesis .rationale{color:var(--muted)}.citations{display:inline-flex;flex-wrap:wrap;gap:3px;margin-left:6px}.citation{padding:1px 5px;border-radius:10px;color:#1e40af;background:#dbeafe;font-size:10px;font-weight:800;text-decoration:none}.citation-missing{color:var(--muted);background:#e2e8f0}.signal{margin-bottom:10px}.signal-heading{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.signal-heading h3{margin:0}.signal-heading span{padding:3px 8px;border-radius:12px;background:#f1f5f9;color:#475569;font-size:10px}.signal-heading time{color:var(--muted);font-size:11px}.role{margin-bottom:8px}.questions,.sources{margin:0;padding:0;list-style:none}.question{display:flex;gap:12px;margin-bottom:10px}.question>span{display:flex;flex:0 0 26px;height:26px;align-items:center;justify-content:center;border-radius:50%;color:#fff;background:#0f172a;font-size:11px;font-weight:800}.question strong{font-size:14px}.question p{margin:3px 0 0;color:var(--muted);font-size:12px}.source{margin-bottom:10px}.source-id{color:#334155;background:#f1f5f9;font-family:ui-monospace,monospace}.source-type{margin-left:6px;color:#1e40af;background:#eff6ff}.source h3{margin:10px 0 3px}.source h3 a{color:var(--ink)}.source-url{display:block;overflow-wrap:anywhere;color:var(--blue);font-size:11px}.empty{color:var(--muted);font-size:13px;font-style:italic}a{color:var(--blue);text-decoration-thickness:1px;text-underline-offset:2px}.footer{margin-top:24px;text-align:center;color:var(--muted);font-size:11px}
  @media(max-width:680px){.report{width:min(100% - 24px,920px);margin-top:12px}.cover{padding:28px 22px}.cover h1{font-size:30px}section{padding:20px}.grid,.columns,.pair{grid-template-columns:1fr}}
  @page{size:auto;margin:14mm} @media print{html,body{background:#fff}.report{width:100%;margin:0}.cover{border-radius:0;-webkit-print-color-adjust:exact;print-color-adjust:exact}section{box-shadow:none;break-inside:auto}.section-heading{break-after:avoid-page}.keep-together,.card,.signal,.question,.source,.group{break-inside:avoid-page}.legend,.badge,.role,.source-id,.source-type,.citation{-webkit-print-color-adjust:exact;print-color-adjust:exact}a{color:inherit}.source-url{color:#334155}.footer{margin-bottom:0}}
</style></head><body><main class="report"><header class="cover"><p class="eyebrow">Sales intelligence brief</p><h1>${escapeHtml(report.company_name)}</h1>${targetLink}<div class="context"><p class="context-label">Seller context</p><p>${escapeHtml(report.seller_offering)}</p></div></header><div class="legend"><span><i></i>Evidence-supported fact</span><span><i></i>Hypothesis to validate</span></div>${sections}<p class="footer">Generated from evidence made available to Company Research Agent. Hypotheses should be validated in conversation.</p></main></body></html>`;
}

export function downloadReportHtml(report: ResearchReport): void {
  const blob = new Blob([buildStandaloneReportHtml(report)], { type: "text/html;charset=utf-8" });
  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = filenameFor(report, "html");
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1_000);
}

export function printReportAsPdf(report: ResearchReport): boolean {
  const printWindow = window.open("", "_blank");
  if (!printWindow) return false;

  printWindow.opener = null;
  printWindow.document.open();
  printWindow.document.write(buildStandaloneReportHtml(report));
  printWindow.document.close();
  printWindow.focus();
  window.setTimeout(() => printWindow.print(), 250);
  return true;
}
