"use client";

import { FormEvent, useEffect, useRef, useState } from "react";

import { ReportView } from "@/components/report-view";
import { researchCompany } from "@/lib/api";
import type { ResearchReport, ResearchStatus } from "@/lib/types";

const RESEARCH_MESSAGES = [
  "Gathering company evidence...",
  "Looking for relevant business signals...",
  "Analyzing seller fit...",
];

function validHttpUrl(value: string): boolean {
  try {
    return ["http:", "https:"].includes(new URL(value).protocol);
  } catch {
    return false;
  }
}

function companyLabel(value: string): string {
  try {
    return new URL(value).hostname.replace(/^www\./, "");
  } catch {
    return value;
  }
}

function formatElapsed(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  const remainder = seconds % 60;
  return minutes ? `${minutes}m ${remainder.toString().padStart(2, "0")}s` : `${remainder}s`;
}

export function ResearchWorkspace() {
  const [targetUrl, setTargetUrl] = useState("");
  const [sellerOffering, setSellerOffering] = useState("");
  const [status, setStatus] = useState<ResearchStatus>("idle");
  const [report, setReport] = useState<ResearchReport | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [validation, setValidation] = useState<{ targetUrl?: string; sellerOffering?: string }>({});
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [messageIndex, setMessageIndex] = useState(0);
  const [submittedCompany, setSubmittedCompany] = useState("");
  const abortController = useRef<AbortController | null>(null);

  useEffect(() => {
    if (status !== "researching") return;
    const timer = window.setInterval(() => setElapsedSeconds((value) => value + 1), 1000);
    const messages = window.setInterval(
      () => setMessageIndex((value) => (value + 1) % RESEARCH_MESSAGES.length),
      4500,
    );
    return () => {
      window.clearInterval(timer);
      window.clearInterval(messages);
    };
  }, [status]);

  useEffect(() => () => abortController.current?.abort(), []);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (status === "researching") return;

    const nextValidation: { targetUrl?: string; sellerOffering?: string } = {};
    const cleanUrl = targetUrl.trim();
    const cleanOffering = sellerOffering.trim();

    if (!cleanUrl) nextValidation.targetUrl = "Enter a company URL.";
    else if (!validHttpUrl(cleanUrl)) nextValidation.targetUrl = "Enter a valid URL beginning with http:// or https://.";
    if (!cleanOffering) nextValidation.sellerOffering = "Describe what you are selling.";
    setValidation(nextValidation);
    if (Object.keys(nextValidation).length) return;

    const controller = new AbortController();
    abortController.current = controller;
    setStatus("researching");
    setError(null);
    setReport(null);
    setElapsedSeconds(0);
    setMessageIndex(0);
    setSubmittedCompany(companyLabel(cleanUrl));

    try {
      const result = await researchCompany({
        targetUrl: cleanUrl,
        sellerOffering: cleanOffering,
        signal: controller.signal,
      });
      setReport(result);
      setStatus("success");
    } catch (requestError) {
      const cancelled = requestError instanceof DOMException && requestError.name === "AbortError";
      setError(
        cancelled
          ? "Research was cancelled. Your inputs are still here when you are ready to retry."
          : requestError instanceof Error
            ? requestError.message
            : "Research failed. Please try again.",
      );
      setStatus("error");
    } finally {
      abortController.current = null;
    }
  }

  return (
    <main className="min-h-screen">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-5 sm:px-8">
          <div>
            <p className="text-sm font-semibold tracking-tight text-slate-950">Company Research Agent</p>
            <p className="mt-0.5 text-xs text-slate-500">Evidence-backed account intelligence</p>
          </div>
          <span className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-600">Research workspace</span>
        </div>
      </header>

      <div className="mx-auto max-w-7xl px-5 py-10 sm:px-8 lg:py-14">
        <section className="mx-auto max-w-3xl">
          <div className="mb-8 text-center">
            <p className="text-sm font-semibold uppercase tracking-[0.18em] text-blue-700">Sales intelligence, tailored to you</p>
            <h1 className="mt-3 text-3xl font-semibold tracking-tight text-slate-950 sm:text-4xl">Research an account before the conversation</h1>
            <p className="mx-auto mt-4 max-w-2xl text-base leading-7 text-slate-600">Combine first-party company evidence with relevant external signals to produce a focused sales brief.</p>
          </div>

          <form onSubmit={handleSubmit} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-7" noValidate>
            <label htmlFor="target-url" className="block text-sm font-semibold text-slate-900">Company URL</label>
            <input
              id="target-url"
              type="url"
              value={targetUrl}
              onChange={(event) => setTargetUrl(event.target.value)}
              placeholder="https://ramp.com"
              disabled={status === "researching"}
              aria-invalid={Boolean(validation.targetUrl)}
              aria-describedby={validation.targetUrl ? "target-url-error" : undefined}
              className="mt-2 w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-base text-slate-950 outline-none transition placeholder:text-slate-400 focus:border-blue-600 focus:ring-4 focus:ring-blue-100 disabled:bg-slate-50"
            />
            {validation.targetUrl && <p id="target-url-error" className="mt-2 text-sm text-red-700">{validation.targetUrl}</p>}

            <label htmlFor="seller-offering" className="mt-5 block text-sm font-semibold text-slate-900">What are you selling?</label>
            <textarea
              id="seller-offering"
              value={sellerOffering}
              onChange={(event) => setSellerOffering(event.target.value)}
              placeholder="Describe your product or service, who it helps, and the problem it solves."
              disabled={status === "researching"}
              rows={5}
              aria-invalid={Boolean(validation.sellerOffering)}
              aria-describedby={validation.sellerOffering ? "seller-offering-error" : "seller-offering-help"}
              className="mt-2 w-full resize-y rounded-xl border border-slate-300 bg-white px-4 py-3 text-base leading-6 text-slate-950 outline-none transition placeholder:text-slate-400 focus:border-blue-600 focus:ring-4 focus:ring-blue-100 disabled:bg-slate-50"
            />
            {validation.sellerOffering ? (
              <p id="seller-offering-error" className="mt-2 text-sm text-red-700">{validation.sellerOffering}</p>
            ) : (
              <p id="seller-offering-help" className="mt-2 text-sm text-slate-500">More context produces a more relevant research plan.</p>
            )}

            <button type="submit" disabled={status === "researching"} className="mt-6 inline-flex w-full items-center justify-center rounded-xl bg-slate-950 px-5 py-3.5 text-sm font-semibold text-white transition hover:bg-slate-800 focus:outline-none focus:ring-4 focus:ring-slate-300 disabled:cursor-not-allowed disabled:bg-slate-400 sm:w-auto">
              {status === "researching" ? "Research in progress" : status === "error" ? "Retry Research" : "Research Company"}
            </button>
          </form>

          {status === "researching" && (
            <section aria-live="polite" className="mt-6 rounded-2xl border border-blue-200 bg-blue-50 p-5 sm:p-6">
              <div className="flex items-start gap-4">
                <span className="mt-1 h-5 w-5 shrink-0 animate-spin rounded-full border-2 border-blue-200 border-t-blue-700" aria-hidden="true" />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <h2 className="font-semibold text-slate-950">Researching {submittedCompany}...</h2>
                    <span className="font-mono text-sm text-blue-800">{formatElapsed(elapsedSeconds)}</span>
                  </div>
                  <p className="mt-2 text-sm font-medium text-blue-900">{RESEARCH_MESSAGES[messageIndex]}</p>
                  <p className="mt-2 text-sm leading-6 text-slate-600">Comprehensive research can take several minutes. Keep this tab open while we gather and analyze evidence.</p>
                  <button type="button" onClick={() => abortController.current?.abort()} className="mt-4 text-sm font-semibold text-red-700 underline decoration-red-300 underline-offset-4 hover:text-red-900">Cancel</button>
                </div>
              </div>
            </section>
          )}

          {status === "error" && error && (
            <section role="alert" className="mt-6 rounded-2xl border border-red-200 bg-red-50 p-5">
              <h2 className="font-semibold text-red-950">Research could not be completed</h2>
              <p className="mt-2 text-sm leading-6 text-red-800">{error}</p>
              <p className="mt-2 text-sm text-slate-600">Review your inputs if needed, then use Retry Research.</p>
            </section>
          )}
        </section>

        {status === "success" && report && <ReportView report={report} />}
      </div>
    </main>
  );
}
