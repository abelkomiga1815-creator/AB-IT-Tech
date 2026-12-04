"use client";

import { useMemo, useState } from "react";
import { Alert } from "@/components/Alert";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import { Loading } from "@/components/Loading";
import { ReportView } from "@/components/ReportView";
import { api, messageOf } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { safeHttpUrl } from "@/lib/safe-url";
import type { AnalysisDetail, AnalysisSummary, InnovationDiscovery, RelatedPaper, SavedSource } from "@/lib/types";
import { useLoad } from "@/lib/useLoad";

export function ResearchPanel({ projectId }: { projectId: string }) {
  const base = `student/projects/${projectId}/research`;
  const analyses = useLoad(() => api.get<AnalysisSummary[]>(`${base}/analyses`));
  const sources = useLoad(() => api.get<SavedSource[]>(`${base}/sources`));
  const [selected, setSelected] = useState<AnalysisDetail | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [pendingDelete, setPendingDelete] = useState<AnalysisSummary | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [innovation, setInnovation] = useState<InnovationDiscovery | null>(null);
  const [innovationLoading, setInnovationLoading] = useState(false);
  const [innovationError, setInnovationError] = useState<string | null>(null);

  const savedTitles = useMemo(
    () => new Set((sources.data ?? []).map((source) => source.title.toLowerCase())),
    [sources.data],
  );

  async function run() {
    setRunning(true);
    setError(null);
    try {
      const created = await api.post<AnalysisDetail>(`${base}/analyses`);
      setSelected(created);
      analyses.reload();
    } catch (failure) {
      setError(messageOf(failure));
    } finally {
      setRunning(false);
    }
  }

  async function discoverInnovation() {
    setInnovationLoading(true);
    setInnovationError(null);
    try {
      setInnovation(await api.post<InnovationDiscovery>(`${base}/innovation-discovery`));
    } catch (failure) {
      setInnovation(null);
      setInnovationError(messageOf(failure));
    } finally {
      setInnovationLoading(false);
    }
  }

  async function copyQuery(query: string) {
    try {
      await navigator.clipboard.writeText(query);
      setNotice("Search query copied.");
    } catch {
      setNotice("Copy unavailable. Select the query text manually.");
    }
  }

  async function open(id: string) {
    setError(null);
    try {
      setSelected(await api.get<AnalysisDetail>(`${base}/analyses/${id}`));
    } catch (failure) {
      setError(messageOf(failure));
    }
  }

  async function save(paper: RelatedPaper) {
    setError(null);
    try {
      await api.post<SavedSource>(`${base}/sources`, {
        title: paper.title,
        authors: paper.authors.join(", ") || null,
        year: paper.year,
        venue: paper.venue,
        doi: paper.doi,
        url: safeHttpUrl(paper.url),
        provider: paper.sources[0] ?? null,
      });
      sources.reload();
    } catch (failure) {
      setError(messageOf(failure));
    }
  }

  async function removeSource(source: SavedSource) {
    try {
      await api.delete(`${base}/sources/${source.id}`);
      sources.reload();
    } catch (failure) {
      setError(messageOf(failure));
    }
  }

  async function removeAnalysis() {
    if (!pendingDelete) {
      return;
    }
    setDeleting(true);
    setDeleteError(null);
    try {
      await api.delete(`${base}/analyses/${pendingDelete.id}`);
      if (selected?.id === pendingDelete.id) {
        setSelected(null);
      }
      setPendingDelete(null);
      setNotice("Research analysis deleted.");
      analyses.reload();
    } catch (failure) {
      setDeleteError(messageOf(failure));
    } finally {
      setDeleting(false);
    }
  }

  return (
    <section className="card section-block">
      <h2>Research assistance</h2>
      <p className="muted">
        Finds related papers in OpenAlex, Crossref and Semantic Scholar and gives you an indicator of how close
        they are to your project. It uses your project title and description. It is a starting point for your own
        reading, not a verdict on your project.
      </p>
      {error && <Alert>{error}</Alert>}
      {notice && <Alert kind="success">{notice}</Alert>}
      <button type="button" className="btn btn-primary" disabled={running} onClick={run}>
        {running ? "Analysing... this can take up to a minute" : "Run research analysis"}
      </button>
      <div className="section-block">
        <h3>Additional Innovation Discovery</h3>
        <p className="muted">
          Generates platform-specific search ideas for practical projects and open-source implementations.
          It does not execute searches or verify that any external projects exist.
        </p>
        <button type="button" className="btn btn-outline" disabled={innovationLoading} onClick={discoverInnovation}>
          {innovationLoading ? "Generating queries..." : "Generate innovation searches"}
        </button>
        {innovationError && (
          <Alert>
            {innovationError}
            <button type="button" className="btn btn-outline btn-small" onClick={discoverInnovation}>Retry</button>
          </Alert>
        )}
        {innovationLoading && <Loading />}
        {innovation && innovation.generationStatus === "generated" && (
          <div className="section-block">
            <p className="muted">
              {innovation.projectContext.problemDomain}: {innovation.projectContext.mainProblem}.
              Intended function: {innovation.projectContext.intendedFunction}.
            </p>
            {(["youtube", "tiktok", "instagram", "facebook", "github"] as const).map((platform) => {
              const data = innovation.platforms[platform];
              if (!data) {
                return <p key={platform} className="muted">{platform}: unavailable.</p>;
              }
              const href = safeHttpUrl(data.searchUrl);
              return (
                <details key={platform} className="section-block" open={platform === "youtube"}>
                  <summary>{platform[0].toUpperCase() + platform.slice(1)}</summary>
                  {data.searchQueries.length === 0 ? (
                    <p className="muted">No search queries were generated for this platform.</p>
                  ) : (
                    <ul className="doc-list">
                      {data.searchQueries.map((item) => (
                        <li key={`${platform}-${item.query}`}>
                          <strong>{item.query}</strong>
                          <p className="hint">Angle: {item.angle}</p>
                          <p className="muted">{item.reason}</p>
                          <div className="doc-actions">
                            <button type="button" className="btn btn-outline btn-small" onClick={() => copyQuery(item.query)}>
                              Copy query
                            </button>
                            {href && (
                              <a className="btn btn-outline btn-small" href={href} target="_blank" rel="noopener noreferrer">
                                Open search
                              </a>
                            )}
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                  {data.hashtags.length > 0 && (
                    <p className="hint">Hashtags: {data.hashtags.join(" ")}</p>
                  )}
                </details>
              );
            })}
          </div>
        )}
        {innovation && innovation.generationStatus === "empty" && (
          <p className="muted">No useful innovation searches could be generated from the available project context.</p>
        )}
      </div>

      {selected && (
        <div className="section-block">
          <h3>Analysis from {formatDate(selected.createdAt)}</h3>
          <ReportView report={selected.report} onSave={save} savedTitles={savedTitles} />
        </div>
      )}

      <h3>Previous analyses</h3>
      {analyses.loading && <Loading />}
      {analyses.error && <Alert>{analyses.error}</Alert>}
      {analyses.data && analyses.data.length === 0 && <p className="muted">No previous research analyses yet.</p>}
      {analyses.data && analyses.data.length > 0 && (
        <ul className="doc-list">
          {analyses.data.map((analysis) => (
            <li key={analysis.id}>
              <div>
                <strong>{formatDate(analysis.createdAt)}</strong>
                <p className="muted">{analysis.papersFound} paper(s) · similarity score in full report</p>
              </div>
              <div className="doc-actions">
                <button type="button" className="btn btn-outline btn-small" onClick={() => open(analysis.id)}>View</button>
                <button
                  type="button"
                  className="btn btn-danger btn-small"
                  onClick={() => {
                    setDeleteError(null);
                    setNotice(null);
                    setPendingDelete(analysis);
                  }}
                >
                  Delete
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}

      <h3>My reading list</h3>
      {sources.loading && <Loading />}
      {sources.data && sources.data.length === 0 && <p className="muted">Save papers from an analysis to build your reading list.</p>}
      {sources.data && sources.data.length > 0 && (
        <ul className="doc-list">
          {sources.data.map((source) => {
            const href = safeHttpUrl(source.url);
            return (
              <li key={source.id}>
                <div>
                  <strong>{href ? <a href={href} target="_blank" rel="noopener noreferrer">{source.title}</a> : source.title}</strong>
                  <p className="muted">{[source.year, source.venue, source.authors].filter(Boolean).join(" · ")}</p>
                </div>
                <button type="button" className="btn btn-danger btn-small" onClick={() => removeSource(source)}>Remove</button>
              </li>
            );
          })}
        </ul>
      )}

      {pendingDelete && (
        <ConfirmDialog
          title="Delete Research Analysis?"
          confirmLabel="Delete analysis"
          busy={deleting}
          error={deleteError}
          onConfirm={removeAnalysis}
          onCancel={() => {
            if (!deleting) {
              setPendingDelete(null);
              setDeleteError(null);
            }
          }}
        >
          <p>
            This permanently deletes the analysis from {formatDate(pendingDelete.createdAt)} and its saved
            report. This action cannot be undone.
          </p>
        </ConfirmDialog>
      )}
    </section>
  );
}
