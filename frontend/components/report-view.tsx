"use client";

import { downloadReportHtml, printReportAsPdf } from "@/lib/export-report";
import type {
  FactualItem,
  InferredItem,
  ResearchReport,
  Source,
} from "@/lib/types";

interface ReportViewProps {
  report: ResearchReport;
}

type SourceMap = Map<string, Source>;

function hostname(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}

function label(value: string): string {
  return value.replaceAll("_", " ").replace(/\b\w/g, (character) => character.toUpperCase());
}

function Citations({ sourceIds, sources }: { sourceIds: string[]; sources: SourceMap }) {
  const resolved = sourceIds.map((id) => sources.get(id)).filter((source): source is Source => Boolean(source));
  if (!resolved.length) return null;

  return (
    <span className="ml-1.5 inline-flex flex-wrap gap-1 align-middle">
      {resolved.map((source) => (
        <a
          key={source.id}
          href={source.url}
          target="_blank"
          rel="noopener noreferrer"
          title={source.title}
          aria-label={`Open source: ${source.title}`}
          className="inline-flex min-w-6 items-center justify-center rounded-full bg-blue-100 px-1.5 py-0.5 text-[11px] font-bold text-blue-800 transition hover:bg-blue-200"
        >
          {source.id}
        </a>
      ))}
    </span>
  );
}

function Fact({ item, sources }: { item: FactualItem; sources: SourceMap }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4">
      <span className="mb-2 inline-flex rounded-md bg-emerald-50 px-2 py-1 text-[11px] font-bold uppercase tracking-wide text-emerald-800">Fact</span>
      <p className="text-sm leading-6 text-slate-700">
        {item.text}
        <Citations sourceIds={item.source_ids} sources={sources} />
      </p>
    </div>
  );
}

function Inference({ item, sources }: { item: InferredItem; sources: SourceMap }) {
  return (
    <div className="rounded-xl border border-amber-200 bg-amber-50/60 p-4">
      <span className="mb-2 inline-flex rounded-md bg-amber-100 px-2 py-1 text-[11px] font-bold uppercase tracking-wide text-amber-900">Hypothesis</span>
      <p className="font-medium leading-6 text-slate-900">
        {item.text}
        <Citations sourceIds={item.supporting_source_ids} sources={sources} />
      </p>
      <p className="mt-2 text-sm leading-6 text-slate-600"><span className="font-semibold text-slate-700">Rationale:</span> {item.rationale}</p>
    </div>
  );
}

function Section({ id, title, description, children }: { id: string; title: string; description?: string; children: React.ReactNode }) {
  return (
    <section id={id} className="scroll-mt-6 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-7">
      <div className="mb-5 border-b border-slate-100 pb-4">
        <h2 className="text-xl font-semibold tracking-tight text-slate-950">{title}</h2>
        {description && <p className="mt-1.5 text-sm leading-6 text-slate-500">{description}</p>}
      </div>
      {children}
    </section>
  );
}

function Empty() {
  return <p className="text-sm italic text-slate-500">No supported information was found.</p>;
}

function FactGroup({ title, items, sources }: { title: string; items: FactualItem[]; sources: SourceMap }) {
  if (!items.length) return null;
  return (
    <div>
      <h3 className="mb-2 text-sm font-semibold text-slate-900">{title}</h3>
      <div className="grid gap-3">{items.map((item, index) => <Fact key={`${title}-${index}`} item={item} sources={sources} />)}</div>
    </div>
  );
}

export function ReportView({ report }: ReportViewProps) {
  const sources = new Map(report.sources.map((source) => [source.id, source]));
  const snapshot = [
    ["Description", report.company_snapshot.description],
    ["Industry", report.company_snapshot.industry],
    ["Headquarters", report.company_snapshot.headquarters],
    ["Business model", report.company_snapshot.business_model],
    ["Company size", report.company_snapshot.company_size],
  ] as const;

  return (
    <article className="mx-auto mt-14 max-w-7xl border-t border-slate-200 pt-10">
      <div className="mb-8 rounded-2xl bg-slate-950 px-6 py-7 text-white sm:px-8 sm:py-9">
        <div className="flex flex-wrap items-start justify-between gap-5">
          <div>
            <p className="text-sm font-semibold uppercase tracking-[0.18em] text-blue-300">Sales intelligence brief</p>
            <h1 className="mt-2 text-3xl font-semibold tracking-tight sm:text-4xl">{report.company_name}</h1>
            <a href={report.target_url} target="_blank" rel="noopener noreferrer" className="mt-2 inline-block text-sm text-slate-300 underline decoration-slate-600 underline-offset-4 hover:text-white">{hostname(report.target_url)}</a>
          </div>
          <details className="group relative z-10">
            <summary className="flex cursor-pointer list-none items-center gap-2 rounded-xl border border-slate-600 bg-slate-800 px-4 py-2.5 text-sm font-semibold text-white transition hover:border-slate-500 hover:bg-slate-700 focus:outline-none focus:ring-4 focus:ring-blue-900 [&::-webkit-details-marker]:hidden">
              Download
              <span aria-hidden="true" className="text-xs text-slate-300 transition group-open:rotate-180">▼</span>
            </summary>
            <div className="absolute right-0 mt-2 w-48 overflow-hidden rounded-xl border border-slate-200 bg-white p-1.5 text-slate-900 shadow-xl">
              <button
                type="button"
                onClick={(event) => {
                  downloadReportHtml(report);
                  event.currentTarget.closest("details")?.removeAttribute("open");
                }}
                className="block w-full rounded-lg px-3 py-2.5 text-left text-sm font-medium hover:bg-slate-100 focus:bg-slate-100 focus:outline-none"
              >
                Download HTML
              </button>
              <button
                type="button"
                onClick={(event) => {
                  const opened = printReportAsPdf(report);
                  event.currentTarget.closest("details")?.removeAttribute("open");
                  if (!opened) window.alert("Allow pop-ups for this site, then try Download PDF again.");
                }}
                className="block w-full rounded-lg px-3 py-2.5 text-left text-sm font-medium hover:bg-slate-100 focus:bg-slate-100 focus:outline-none"
              >
                Download PDF
              </button>
            </div>
          </details>
        </div>
        <div className="mt-6 max-w-4xl border-t border-slate-700 pt-5">
          <p className="text-xs font-bold uppercase tracking-wide text-slate-400">Seller context</p>
          <p className="mt-2 text-sm leading-6 text-slate-200">{report.seller_offering}</p>
        </div>
      </div>

      <div className="grid items-start gap-8 lg:grid-cols-[220px_minmax(0,1fr)]">
        <nav aria-label="Report sections" className="hidden rounded-xl border border-slate-200 bg-white p-4 lg:sticky lg:top-6 lg:block">
          <p className="px-2 text-xs font-bold uppercase tracking-wide text-slate-400">In this brief</p>
          <ol className="mt-2 space-y-0.5 text-sm text-slate-600">
            {[
              ["snapshot", "Company Snapshot"], ["why-now", "Why Now"], ["signals", "Recent Signals"],
              ["priorities", "Strategic Priorities"], ["pain-points", "Likely Pain Points"], ["fit", "Fit Hypotheses"],
              ["committee", "Buying Committee"], ["objections", "Likely Objections"], ["questions", "Discovery Questions"],
              ["angles", "Conversation Angles"], ["offering", "What They Sell"], ["customers", "ICP and Customers"],
              ["competitors", "Competitors"], ["technology", "Technology Signals"], ["sources", "Sources"],
            ].map(([id, title]) => <li key={id}><a href={`#${id}`} className="block rounded-lg px-2 py-1.5 hover:bg-slate-50 hover:text-slate-950">{title}</a></li>)}
          </ol>
        </nav>

        <div className="min-w-0 space-y-6">
          <Section id="snapshot" title="Company Snapshot">
            <dl className="grid gap-4 sm:grid-cols-2">
              {snapshot.filter((entry) => entry[1]).map(([name, item]) => (
                <div key={name} className={name === "Description" ? "sm:col-span-2" : ""}>
                  <dt className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-500">{name}</dt>
                  <dd><Fact item={item as FactualItem} sources={sources} /></dd>
                </div>
              ))}
            </dl>
          </Section>

          <Section id="why-now" title="Why Now" description="Evidence-backed triggers paired with seller-relevant interpretation.">
            {report.why_now.length ? <div className="space-y-4">{report.why_now.map((item, index) => (
              <div key={index} className="grid gap-3 xl:grid-cols-2"><Fact item={item.trigger} sources={sources} /><Inference item={item.relevance} sources={sources} /></div>
            ))}</div> : <Empty />}
          </Section>

          <Section id="signals" title="Recent Signals">
            {report.recent_signals.length ? <div className="space-y-3">{report.recent_signals.map((signal, index) => (
              <div key={`${signal.title}-${index}`} className="rounded-xl border border-slate-200 p-4">
                <div className="mb-2 flex flex-wrap items-center gap-2">
                  <h3 className="font-semibold text-slate-950">{signal.title}</h3>
                  <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-600">{label(signal.category)}</span>
                  {signal.date && <time className="text-xs text-slate-500">{signal.date}</time>}
                </div>
                <p className="text-sm leading-6 text-slate-700">{signal.detail.text}<Citations sourceIds={signal.detail.source_ids} sources={sources} /></p>
              </div>
            ))}</div> : <Empty />}
          </Section>

          <Section id="priorities" title="Strategic Priorities" description="Inferences to validate, not verified company statements.">
            {report.strategic_priorities.length ? <div className="grid gap-3">{report.strategic_priorities.map((item, index) => <Inference key={index} item={item} sources={sources} />)}</div> : <Empty />}
          </Section>

          <Section id="pain-points" title="Likely Pain Points" description="Seller-relevant hypotheses grounded in available evidence.">
            {report.likely_pain_points.length ? <div className="grid gap-3">{report.likely_pain_points.map((item, index) => <Inference key={index} item={item} sources={sources} />)}</div> : <Empty />}
          </Section>

          <Section id="fit" title="Fit Hypotheses">
            {report.fit_hypotheses.length ? <div className="grid gap-3">{report.fit_hypotheses.map((item, index) => <Inference key={index} item={item} sources={sources} />)}</div> : <Empty />}
          </Section>

          <Section id="committee" title="Buying Committee" description="Likely roles to investigate; no individual is presented as a verified buyer.">
            {report.buying_committee.length ? <div className="grid gap-3 sm:grid-cols-2">{report.buying_committee.map((member, index) => (
              <div key={`${member.role}-${index}`} className="rounded-xl border border-amber-200 bg-amber-50/60 p-4">
                <span className="rounded-full bg-amber-100 px-2.5 py-1 text-xs font-semibold text-amber-900">{label(member.buying_role)}</span>
                <h3 className="mt-3 font-semibold text-slate-950">{member.role}</h3>
                <p className="mt-2 text-sm leading-6 text-slate-700">{member.why_they_care.text}<Citations sourceIds={member.why_they_care.supporting_source_ids} sources={sources} /></p>
                <p className="mt-2 text-xs leading-5 text-slate-500">{member.why_they_care.rationale}</p>
              </div>
            ))}</div> : <Empty />}
          </Section>

          <Section id="objections" title="Likely Objections">
            {report.likely_objections.length ? <div className="grid gap-3">{report.likely_objections.map((item, index) => <Inference key={index} item={item} sources={sources} />)}</div> : <Empty />}
          </Section>

          <Section id="questions" title="Discovery Questions">
            {report.discovery_questions.length ? <ol className="space-y-3">{report.discovery_questions.map((item, index) => (
              <li key={index} className="flex gap-4 rounded-xl border border-slate-200 p-4">
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-950 text-xs font-bold text-white">{index + 1}</span>
                <div><p className="font-medium leading-6 text-slate-950">{item.question}</p><p className="mt-1 text-sm leading-6 text-slate-500">{item.purpose}</p></div>
              </li>
            ))}</ol> : <Empty />}
          </Section>

          <Section id="angles" title="Conversation Angles">
            {report.conversation_angles.length ? <div className="grid gap-3">{report.conversation_angles.map((item, index) => (
              <div key={index}><h3 className="mb-2 font-semibold text-slate-950">{item.topic}</h3><Inference item={item.rationale} sources={sources} /></div>
            ))}</div> : <Empty />}
          </Section>

          <Section id="offering" title="What They Sell">
            <div className="space-y-5">
              <FactGroup title="Products and services" items={report.what_they_sell.products_and_services} sources={sources} />
              <FactGroup title="Categories" items={report.what_they_sell.categories} sources={sources} />
              <div><h3 className="mb-2 text-sm font-semibold text-slate-900">Positioning</h3><Fact item={report.what_they_sell.positioning} sources={sources} /></div>
            </div>
          </Section>

          <Section id="customers" title="ICP and Customers">
            <div className="grid gap-5 sm:grid-cols-2">
              <FactGroup title="Target customers" items={report.icp_and_customers.target_customers} sources={sources} />
              <FactGroup title="Company sizes" items={report.icp_and_customers.company_sizes} sources={sources} />
              <FactGroup title="Industries" items={report.icp_and_customers.industries} sources={sources} />
              <FactGroup title="Customer segments" items={report.icp_and_customers.customer_segments} sources={sources} />
              <FactGroup title="Customer examples" items={report.icp_and_customers.customer_examples} sources={sources} />
            </div>
          </Section>

          <Section id="competitors" title="Competitors">
            {report.competitors.length ? <div className="grid gap-3 sm:grid-cols-2">{report.competitors.map((competitor, index) => (
              <div key={`${competitor.name}-${index}`}><h3 className="mb-2 font-semibold text-slate-950">{competitor.name}</h3><Fact item={competitor.relevance} sources={sources} /></div>
            ))}</div> : <Empty />}
          </Section>

          <Section id="technology" title="Technology Signals">
            {report.technology_signals.length ? <div className="grid gap-3 sm:grid-cols-2">{report.technology_signals.map((signal, index) => (
              <div key={`${signal.technology}-${index}`}><h3 className="mb-2 font-semibold text-slate-950">{signal.technology}</h3><Fact item={signal.context} sources={sources} /></div>
            ))}</div> : <Empty />}
          </Section>

          <Section id="sources" title="Sources" description={`${report.sources.length} sources were made available for this report.`}>
            {report.sources.length ? <ol className="space-y-3">{report.sources.map((source) => (
              <li key={source.id} className="rounded-xl border border-slate-200 p-4">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded bg-slate-100 px-2 py-1 font-mono text-xs font-semibold text-slate-700">{source.id}</span>
                  <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${source.source_type === "first_party" ? "bg-emerald-50 text-emerald-800" : "bg-blue-50 text-blue-800"}`}>{label(source.source_type)}</span>
                </div>
                <a href={source.url} target="_blank" rel="noopener noreferrer" className="mt-3 block font-semibold leading-6 text-slate-950 hover:text-blue-700 hover:underline">{source.title}</a>
                <p className="mt-1 break-all text-xs text-slate-500">{hostname(source.url)}</p>
                {source.context && <p className="mt-3 text-sm leading-6 text-slate-600">{source.context}</p>}
              </li>
            ))}</ol> : <Empty />}
          </Section>
        </div>
      </div>
    </article>
  );
}
