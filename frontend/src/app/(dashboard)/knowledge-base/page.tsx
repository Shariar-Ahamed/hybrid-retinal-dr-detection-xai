"use client";

import React, { useMemo, useState } from "react";
import { AlertTriangle, BookOpen, ExternalLink, Loader2, Search, Send } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { Input } from "@/components/ui/Input";
import { Modal } from "@/components/ui/Modal";
import { PageHeader } from "@/components/ui/PageHeader";
import { Tabs } from "@/components/ui/Tabs";
import { queryClinicalRag } from "@/lib/api/analysis";
import { ApiClientError } from "@/lib/api/client";
import type { ClinicalRagQueryResponse } from "@/lib/api/types";
import { KNOWLEDGE_ARTICLES } from "@/mock-data/knowledge-base";
import type { KnowledgeArticle } from "@/types/retinal";

const CATEGORIES = [
  "All",
  "Diagnosis & Grading",
  "Referable DR Triage",
  "Vision-Threatening DR",
  "Medication Safeguard",
  "Systemic & CV Risk",
  "AI Governance",
] as const;

export default function KnowledgeBasePage() {
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState<string>("All");
  const [ragInput, setRagInput] = useState("");
  const [ragLoading, setRagLoading] = useState(false);
  const [ragError, setRagError] = useState<string | null>(null);
  const [ragReply, setRagReply] = useState<ClinicalRagQueryResponse | null>(null);
  const [selectedDoc, setSelectedDoc] = useState<KnowledgeArticle | null>(null);

  const filteredDocs = useMemo(() => {
    const q = search.trim().toLowerCase();
    return KNOWLEDGE_ARTICLES.filter((doc) => {
      const matchesCat = category === "All" || doc.category === category;
      const matchesQuery =
        !q ||
        doc.docId.toLowerCase().includes(q) ||
        doc.title.toLowerCase().includes(q) ||
        doc.content.toLowerCase().includes(q) ||
        doc.source.toLowerCase().includes(q);
      return matchesCat && matchesQuery;
    });
  }, [search, category]);

  const handleAskQuestion = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const cleaned = ragInput.trim();
    if (cleaned.length < 3 || ragLoading) {
      setRagError("Please enter at least 3 characters to query the live Clinical RAG engine.");
      return;
    }

    setRagError(null);
    setRagLoading(true);
    try {
      const res = await queryClinicalRag({
        question: cleaned,
        top_k: 5,
        include_sources: true,
      });
      setRagReply(res);
    } catch (err) {
      setRagError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to reach the Clinical RAG backend right now."
      );
    } finally {
      setRagLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Clinical Knowledge Base & RAG Explorer"
        description="Query the live FastAPI Clinical Guideline RAG (WHO, ICO, IDF, PMC via BGE + BM25) and browse curated reference protocols."
        badgeText="Live Backend RAG • BGE + BM25"
      />

      {/* Interactive Live Clinical RAG Question Input */}
      <Card padding="md">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <div className="flex items-center gap-2">
            <BookOpen className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
            <h2 className="text-base font-bold text-[#0F172A]">
              Ask the Live Clinical Guideline RAG
            </h2>
          </div>
          <Badge tone="primary">POST /api/v1/clinical-rag/query</Badge>
        </div>
        <form onSubmit={handleAskQuestion} className="flex flex-col sm:flex-row gap-2.5">
          <Input
            value={ragInput}
            onChange={(e) => setRagInput(e.target.value)}
            placeholder="e.g. What safeguards apply to pioglitazone, rapid HbA1c drop, or 4-2-1 rule?"
          />
          <Button type="submit" variant="primary" size="md" className="shrink-0" disabled={ragLoading}>
            {ragLoading ? (
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            ) : (
              <Send className="h-4 w-4" aria-hidden="true" />
            )}
            {ragLoading ? "Querying..." : "Query Guidelines"}
          </Button>
        </form>

        {ragError && (
          <div
            role="alert"
            className="mt-3 rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-3.5 py-2.5 flex items-start gap-2 text-xs text-[#991B1B]"
          >
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" aria-hidden="true" />
            <span>{ragError}</span>
          </div>
        )}

        {ragReply && (
          <div className="mt-4 rounded-xl border border-[#BFDBFE] bg-[#EFF6FF]/60 p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <Badge
                tone={
                  ragReply.answer_status === "grounded"
                    ? "success"
                    : ragReply.evidence_sufficient
                      ? "primary"
                      : "warning"
                }
              >
                {ragReply.answer_status === "grounded"
                  ? "Grounded Clinical Synthesis"
                  : ragReply.evidence_sufficient
                    ? "Evidence-Backed Retrieval"
                    : "Insufficient Evidence"}
              </Badge>
              <span className="text-[11px] font-medium text-[#475569]">
                {ragReply.retrieval_metadata.embedding_model} •{" "}
                {ragReply.processing_duration_ms.toFixed(0)} ms
              </span>
            </div>

            {ragReply.evidence_sufficient === false && ragReply.abstention_reason && (
              <p className="text-xs font-semibold text-[#92400E]">
                Abstention Notice: {ragReply.abstention_reason}
              </p>
            )}

            <p className="text-sm text-[#0F172A] leading-relaxed whitespace-pre-line">
              {ragReply.answer}
            </p>

            {ragReply.citations.length > 0 && (
              <div className="space-y-2 pt-2 border-t border-[#BFDBFE]">
                <p className="text-xs font-bold text-[#1E3A8A]">
                  Verified Guideline Citations ({ragReply.citations.length})
                </p>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                  {ragReply.citations.map((cit) => (
                    <div
                      key={cit.citation_id}
                      className="rounded-lg border border-[#DBEAFE] bg-white p-3 space-y-1 text-xs"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono font-bold text-[#2563EB]">
                          [{cit.chunk_id}]
                        </span>
                        {cit.page_number !== null && (
                          <Badge tone="neutral">Page {cit.page_number}</Badge>
                        )}
                      </div>
                      <p className="font-bold text-[#0F172A]">{cit.document_title}</p>
                      <p className="text-[#475569]">
                        {cit.organization ? `${cit.organization} • ` : ""}
                        {cit.section}
                      </p>
                      <p className="text-[#334155] leading-relaxed">
                        {cit.supporting_excerpt}
                      </p>
                      {cit.source_url && (
                        <a
                          href={cit.source_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 font-semibold text-[#2563EB] hover:underline"
                        >
                          Source Reference
                          <ExternalLink className="h-3 w-3" aria-hidden="true" />
                        </a>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </Card>

      {/* Search & Category Filter */}
      <div className="space-y-3">
        <Input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Filter guidelines by doc ID, title, source, or keyword..."
          leftAddon={<Search className="h-4 w-4" aria-hidden="true" />}
        />

        <Tabs
          activeId={category}
          onChange={setCategory}
          items={CATEGORIES.map((cat) => ({
            id: cat,
            label: cat,
            count:
              cat === "All"
                ? KNOWLEDGE_ARTICLES.length
                : KNOWLEDGE_ARTICLES.filter((d) => d.category === cat).length,
          }))}
        />
      </div>

      {/* Guideline Cards */}
      {filteredDocs.length === 0 ? (
        <EmptyState
          title="No matching guidelines"
          description="Try another clinical search term or switch back to All categories."
          action={
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setSearch("");
                setCategory("All");
              }}
            >
              Reset Filter
            </Button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {filteredDocs.map((doc) => (
            <Card key={doc.docId} padding="md" className="flex flex-col justify-between">
              <div>
                <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                  <span className="font-mono text-xs font-bold text-[#2563EB]">
                    [{doc.docId}]
                  </span>
                  <Badge tone="neutral">{doc.category}</Badge>
                </div>
                <h3 className="text-base font-bold text-[#0F172A]">
                  {doc.title}
                </h3>
                <p className="mt-1 text-xs text-[#64748B]">{doc.source}</p>
                <p className="mt-3 text-sm text-[#334155] leading-relaxed">
                  {doc.content}
                </p>
              </div>
              <div className="mt-4 pt-3 border-t border-[#E2E8F0] flex items-center justify-between">
                <span className="text-[11px] font-medium text-[#64748B]">
                  Applicable Grades: {doc.gradeTags.map((g) => `G${g}`).join(", ")}
                </span>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setSelectedDoc(doc)}
                >
                  Inspect Reference
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}

      <Modal
        open={selectedDoc !== null}
        onClose={() => setSelectedDoc(null)}
        title={selectedDoc ? `[${selectedDoc.docId}] ${selectedDoc.title}` : ""}
        subtitle={selectedDoc?.source}
      >
        {selectedDoc && (
          <div className="space-y-4">
            <div className="flex flex-wrap gap-2">
              <Badge tone="primary">{selectedDoc.category}</Badge>
              <Badge tone="success">Curated Repository Reference</Badge>
            </div>
            <p className="text-sm text-[#334155] leading-relaxed">
              {selectedDoc.content}
            </p>
            <div className="flex justify-end">
              <Button
                variant="primary"
                size="sm"
                onClick={() => setSelectedDoc(null)}
              >
                Close
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
