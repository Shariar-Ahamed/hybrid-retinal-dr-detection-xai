"use client";

import React, { useMemo, useState } from "react";
import { BookOpen, Search, Send } from "lucide-react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { Input } from "@/components/ui/Input";
import { Modal } from "@/components/ui/Modal";
import { PageHeader } from "@/components/ui/PageHeader";
import { Tabs } from "@/components/ui/Tabs";
import { DemoBanner } from "@/components/shared/DemoBanner";
import {
  KNOWLEDGE_ARTICLES,
  runDemoRagSearch,
} from "@/mock-data/knowledge-base";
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
  const [ragReply, setRagReply] = useState<{
    summary: string;
    matched: KnowledgeArticle[];
  } | null>(null);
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

  const handleAskQuestion = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setRagReply(runDemoRagSearch(ragInput));
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Clinical Knowledge Base & RAG Explorer"
        description="Browse curated ICDR, ETDRS, ADA, and PredictRx clinical guidelines and test local keyword Q&A."
        badgeText="Verified Corpus • Demo Search"
      />

      <DemoBanner
        title="Local Keyword RAG Demo"
        message="Guideline entries come directly from the repository's curated corpus. Interactive Q&A uses local keyword matching until the upgraded dense + BM25 backend RAG connects."
      />

      {/* Interactive RAG Question Input */}
      <Card padding="md">
        <div className="flex items-center gap-2 mb-3">
          <BookOpen className="h-4 w-4 text-[#2563EB]" aria-hidden="true" />
          <h2 className="text-base font-bold text-[#0F172A]">
            Ask the Clinical Guideline Base (Demo)
          </h2>
        </div>
        <form onSubmit={handleAskQuestion} className="flex flex-col sm:flex-row gap-2.5">
          <Input
            value={ragInput}
            onChange={(e) => setRagInput(e.target.value)}
            placeholder="e.g. What safeguards apply to pioglitazone, rapid HbA1c drop, or 4-2-1 rule?"
          />
          <Button type="submit" variant="primary" size="md" className="shrink-0">
            <Send className="h-4 w-4" aria-hidden="true" />
            Query Guidelines
          </Button>
        </form>
        {ragReply && (
          <div className="mt-4 rounded-xl border border-[#BFDBFE] bg-[#EFF6FF] p-4 space-y-2">
            <p className="text-xs font-semibold text-[#1E3A8A]">
              {ragReply.summary}
            </p>
            {ragReply.matched.length > 0 && (
              <div className="flex flex-wrap gap-1.5 pt-1">
                {ragReply.matched.map((doc) => (
                  <button
                    key={doc.docId}
                    type="button"
                    onClick={() => setSelectedDoc(doc)}
                    className="font-mono text-[11px] font-bold px-2 py-0.5 rounded-md bg-white border border-[#BFDBFE] text-[#2563EB] hover:bg-[#DBEAFE] cursor-pointer"
                  >
                    [{doc.docId}]
                  </button>
                ))}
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
