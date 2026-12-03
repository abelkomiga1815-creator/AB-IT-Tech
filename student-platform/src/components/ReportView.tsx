"use client";
import { Alert } from "@/components/Alert";
import {
  allProvidersFailed,
  formatScore,
  hasSourceProblems,
  optionalTextArray,
  providerLabel,
  SOURCE_STATUS_LABELS,
} from "@/lib/research";
import { safeHttpUrl } from "@/lib/safe-url";
import type { RelatedPaper, ResearchReport } from "@/lib/types";

function PaperLink({ title, url }: { title: string; url: string | null }) {
  const href = safeHttpUrl(url);
  return href ? (
    <a href={href} target="_blank" rel="noopener noreferrer">{title}</a>
  ) : (
    <span>{title}</span>
  );
}

function relevanceBadge(category: string | undefined) {
  const labels: Record<string, string> = {
    directly_relevant: "Directly relevant",
    partially_relevant: "Partially relevant",
    not_relevant: "Not relevant",
  };
  return category ? (labels[category] ?? category) : "";
}

/**
 * Shows an AI engine report. Retrieved facts (Part 1) and the tool's
 * interpretation (Part 2) are kept visibly apart, and the disclaimers and
 * source problems are always shown. Papers are organised by relevance
 * category: directly relevant first, then partially relevant. NOT_RELEVANT
 * papers are excluded from the normal results.
 */
interface ReportViewProps {
  report: ResearchReport;
  /** Called when the student saves a paper; omit to hide the save buttons. */
  onSave?: (paper: RelatedPaper) => void;
  savedTitles?: Set<string>;
}

export function ReportView({ report, onSave, savedTitles }: ReportViewProps) {
  const { retrieved, analysis } = report;
  const similarity = analysis.similarity;
  const { sources, relatedWork } = retrieved;
  const totalPapers = relatedWork.length;
  const hasProblems = hasSourceProblems(sources);
  const allFailed = allProvidersFailed(sources);

  const synthesis = analysis.relatedWorksSynthesis;
  const directlyRelevant = synthesis?.directlyRelevant ?? [];
  const partiallyRelevant = synthesis?.partiallyRelevant ?? [];
  const gapAnalysis = analysis.overallGapAnalysis;

  return (
    <div className="report">
      {totalPapers > 0 ? (
        <Alert kind="info">
          <strong>Research analysis completed</strong>
          <p>
            We found {totalPapers} relevant academic paper(s) from the available research sources.
            {retrieved.uniquePapers !== undefined && retrieved.uniquePapers !== totalPapers && (
              <span>
                ({retrieved.uniquePapers} unique paper(s) after deduplication; {totalPapers} are relevant.)
              </span>
            )}
          </p>
          {hasProblems && (
            <p className="muted">
              Some additional academic sources are temporarily unavailable. More results may become available when
              those sources recover.
            </p>
          )}
        </Alert>
      ) : allFailed ? (
        <Alert kind="error">
          <strong>Research analysis could not retrieve results</strong>
          <p>All research sources are temporarily unavailable. Please try again later.</p>
        </Alert>
      ) : (
        <p className="muted">No papers were retrieved from the available research sources.</p>
      )}

      <h3>Part 1. Found in the sources</h3>
      <ul className="source-status">
        {sources.map((source) => (
          <li key={source.provider}>
            <strong>{providerLabel(source.provider)}</strong>: {SOURCE_STATUS_LABELS[source.status]}
            {source.papersFound > 0 ? ` (${source.papersFound} paper${source.papersFound === 1 ? "" : "s"})` : ""}
          </li>
        ))}
      </ul>

      {totalPapers > 0 ? (
        <ul className="paper-list">
          {directlyRelevant.length > 0 && (
            <>
              <li className="section-header">Directly Relevant Research</li>
              {directlyRelevant.map((paper) => (
                <li key={`${paper.doi ?? paper.title}`} className="relevance-directly">
                  <div className="row-between">
                    <strong><PaperLink title={paper.title} url={paper.url} /></strong>
                    {onSave && (
                      <button
                        type="button"
                        className="btn btn-outline btn-small"
                        disabled={savedTitles?.has(paper.title.toLowerCase())}
                        onClick={() => onSave(paper)}
                      >
                        {savedTitles?.has(paper.title.toLowerCase()) ? "Saved" : "Save to reading list"}
                      </button>
                    )}
                  </div>
                  <p className="muted">
                    {[paper.year, paper.venue, paper.authors.slice(0, 3).join(", ")].filter(Boolean).join(" · ")}
                  </p>
                  <p className="hint">
                    Similarity to your project: {formatScore(paper.similarityScore)}
                    {paper.basis === "title_only" ? " (title only)" : ""}
                    {paper.evidenceTerms?.length > 0 ? ` · evidence: ${paper.evidenceTerms.join(", ")}` : ""}
                  </p>
                  {paper.relevanceExplanation && (
                    <p className="hint">
                      <span className="relevance-badge">{relevanceBadge(paper.relevanceClassification)}</span>{" "}
                      {paper.relevanceExplanation}
                    </p>
                  )}
                </li>
              ))}
            </>
          )}
          {partiallyRelevant.length > 0 && (
            <>
              <li className="section-header">Partially Relevant Research</li>
              {partiallyRelevant.map((paper) => (
                <li key={`${paper.doi ?? paper.title}`} className="relevance-partially">
                  <div className="row-between">
                    <strong><PaperLink title={paper.title} url={paper.url} /></strong>
                    {onSave && (
                      <button
                        type="button"
                        className="btn btn-outline btn-small"
                        disabled={savedTitles?.has(paper.title.toLowerCase())}
                        onClick={() => onSave(paper)}
                      >
                        {savedTitles?.has(paper.title.toLowerCase()) ? "Saved" : "Save to reading list"}
                      </button>
                    )}
                  </div>
                  <p className="muted">
                    {[paper.year, paper.venue, paper.authors.slice(0, 3).join(", ")].filter(Boolean).join(" · ")}
                  </p>
                  <p className="hint">
                    Similarity to your project: {formatScore(paper.similarityScore)}
                    {paper.basis === "title_only" ? " (title only)" : ""}
                    {paper.evidenceTerms?.length > 0 ? ` · evidence: ${paper.evidenceTerms.join(", ")}` : ""}
                  </p>
                  {paper.relevanceExplanation && (
                    <p className="hint">
                      <span className="relevance-badge">{relevanceBadge(paper.relevanceClassification)}</span>{" "}
                      {paper.relevanceExplanation}
                    </p>
                  )}
                </li>
              ))}
            </>
          )}
        </ul>
      ) : null}

      <h3>Part 2. Analysis by this tool (interpretation, not fact)</h3>

      <div className="similarity">
        <p>
          <strong>Similarity:</strong>{" "}
          {Number.isFinite(similarity.maxScore)
            ? `${(similarity.maxScore * 100).toFixed(0)}%`
            : "not available"}
          {similarity.papersCompared > 0 && (
            <span className="muted">
              ({similarity.papersCompared} paper{similarity.papersCompared === 1 ? "" : "s"} compared)
            </span>
          )}
        </p>
        <p>{similarity.explanation}</p>
        <p className="hint">{similarity.disclaimer}</p>
      </div>

      {synthesis && synthesis.narrative ? (
        <>
          <h4>Related works analysis</h4>
          <div className="synthesis-narrative" dangerouslySetInnerHTML={{ __html: synthesis.narrative.replace(/\n\n/g, "</p><p>").replace(/\n/g, "<br />") }} />
          {synthesis.limitationNote && (
            <p className="hint">{synthesis.limitationNote}</p>
          )}
        </>
      ) : (
        <p className="muted">No related works synthesis is available for this analysis.</p>
      )}

      <h4>Overall research gap analysis</h4>
      {gapAnalysis ? (
        <>
          <p>{gapAnalysis.caveat ?? "No historical gap caveat is available."}</p>
          {optionalTextArray(gapAnalysis.establishedResearch).length > 0 && (
            <>
              <p><strong>What existing research has addressed:</strong></p>
              <ul className="gap-list">
                {optionalTextArray(gapAnalysis.establishedResearch).map((item, index) => (
                  <li key={index}>{item}</li>
                ))}
              </ul>
            </>
          )}
          {optionalTextArray(gapAnalysis.explicitLimitations).length > 0 && (
            <>
              <p><strong>Explicit limitations reported by other authors:</strong></p>
              <ul className="gap-list">
                {optionalTextArray(gapAnalysis.explicitLimitations).map((item: string, index: number) => (
                  <li key={index}>{item}</li>
                ))}
              </ul>
            </>
          )}
          {optionalTextArray(gapAnalysis.inferredOpportunities).length > 0 && (
            <>
              <p><strong>Research opportunities (inferred from available evidence):</strong></p>
              <ul className="gap-list">
                {optionalTextArray(gapAnalysis.inferredOpportunities).map((item, index) => (
                  <li key={index}>{item}</li>
                ))}
              </ul>
            </>
          )}
          {optionalTextArray(gapAnalysis.insufficientlyAddressed).length > 0 && (
            <>
              <p><strong>Insufficiently addressed areas:</strong></p>
              <ul className="gap-list">
                {optionalTextArray(gapAnalysis.insufficientlyAddressed).map((item: string, index: number) => (
                  <li key={index}>{item}</li>
                ))}
              </ul>
            </>
          )}
          {optionalTextArray(gapAnalysis.insufficientEvidence).length > 0 && (
            <>
              <p><strong>Insufficient evidence:</strong></p>
              <ul className="gap-list">
                {optionalTextArray(gapAnalysis.insufficientEvidence).map((item: string, index: number) => (
                  <li key={index}>{item}</li>
                ))}
              </ul>
            </>
          )}
        </>
      ) : (
        <p className="muted">No overall research gap analysis is available for this analysis.</p>
      )}

      {analysis.noveltyAssessment && (
        <>
          <h4>Standalone novelty assessment</h4>
          <p>{analysis.noveltyAssessment.conclusion}</p>
          <ul className="gap-list">
            {analysis.noveltyAssessment.dimensions.map((item) => (
              <li key={item.dimension}>
                <strong>{item.dimension.replaceAll("_", " ")}:</strong> {item.assessment}
                {item.uncertainty ? ` ${item.uncertainty}` : ""}
              </li>
            ))}
          </ul>
          <p className="hint">{analysis.noveltyAssessment.caveat}</p>
        </>
      )}

      {analysis.relatedTerms.length > 0 && (
        <>
          <h4>Terms common in related papers but missing from your text</h4>
          <p>{analysis.relatedTerms.map((term) => term.term).join(", ")}</p>
        </>
      )}

      {analysis.alternativeTitles.length > 0 && (
        <>
          <h4>Alternative title ideas (to discuss with your supervisor)</h4>
          <ul>
            {analysis.alternativeTitles.map((item) => (
              <li key={item.title}>{item.title} <span className="hint">({item.rationale})</span></li>
            ))}
          </ul>
        </>
      )}

      <h4>Notices</h4>
      <ul className="hint">
        {report.notices.map((notice) => (
          <li key={notice}>{notice}</li>
        ))}
      </ul>
    </div>
  );
}
