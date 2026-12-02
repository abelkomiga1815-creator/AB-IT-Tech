"use client";

import { useCallback, useState, type FormEvent } from "react";
import { Alert } from "@/components/Alert";
import { Loading } from "@/components/Loading";
import { ProgressBar } from "@/components/ProgressBar";
import { api, messageOf } from "@/lib/api";
import { PROJECT_STAGES, labelOf } from "@/lib/constants";
import { formatDate, formatPercentOneDecimal } from "@/lib/format";
import type { Milestone, MilestoneStatus, ProgressEntry, ProjectStage } from "@/lib/types";
import { useLoad } from "@/lib/useLoad";

type StageStatusEntry = { stage: ProjectStage; label: string; status: MilestoneStatus };

export function ProgressPanel({ projectId, onChanged }: { projectId: string; onChanged: () => void }) {
  const project = useLoad(() => api.get<{ progressPercent: number }>(`student/projects/${projectId}`));
  const milestones = useLoad<Milestone[]>(() => api.get<Milestone[]>(`student/projects/${projectId}/milestones`));
  const history = useLoad<ProgressEntry[]>(() => api.get<ProgressEntry[]>(`student/projects/${projectId}/progress`));

  const [stage, setStage] = useState<ProjectStage>("TOPIC_SELECTION");
  const [note, setNote] = useState("");
  const [description, setDescription] = useState("");
  const [activities, setActivities] = useState("");
  const [milestoneStatus, setMilestoneStatus] = useState<MilestoneStatus>("PENDING");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Completion percentage comes from the backend (authoritative).
  const completionPercent = project.data?.progressPercent ?? 0;

  // Build stage entries with their current milestone status.
  const stageEntries: StageStatusEntry[] = PROJECT_STAGES.map((s) => {
    const milestone = milestones.data?.find((m) => m.stage === s.value);
    return { stage: s.value, label: s.label, status: milestone?.status ?? "PENDING" };
  });

  const completedCount = stageEntries.filter((e) => e.status === "COMPLETED").length;

  const milestoneLabel = (status: MilestoneStatus): string => {
    switch (status) {
      case "PENDING": return "Pending";
      case "IN_PROGRESS": return "In Progress";
      case "COMPLETED": return "Completed";
    }
  };

  const statusColor = (status: MilestoneStatus): string => {
    switch (status) {
      case "PENDING": return "text-muted";
      case "IN_PROGRESS": return "text-primary";
      case "COMPLETED": return "text-success";
    }
  };

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.post(`student/projects/${projectId}/progress`, {
        stage,
        percentComplete: completionPercent,
        note: note || null,
        description: description || null,
        activities: activities || null,
        milestoneStatus,
      });
      setNote("");
      setDescription("");
      setActivities("");
      setMilestoneStatus("PENDING");
      history.reload();
      milestones.reload();
      project.reload();
      onChanged();
    } catch (failure) {
      setError(messageOf(failure));
    } finally {
      setBusy(false);
    }
  }

  async function updateMilestoneStatus(targetStage: ProjectStage, newStatus: MilestoneStatus) {
    setBusy(true);
    setError(null);
    try {
      await api.put(`student/projects/${projectId}/milestones/${targetStage}`, {
        status: newStatus,
      });
      milestones.reload();
      project.reload();
      onChanged();
    } catch (failure) {
      setError(messageOf(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card section-block">
      <h2>Progress</h2>
      {error && <Alert>{error}</Alert>}

      {/* Overall completion */}
      <div className="form-row" style={{ marginBottom: "1rem" }}>
        <ProgressBar percent={completionPercent} label="Overall completion" />
        <span className="muted" style={{ marginLeft: "0.5rem" }}>
          {formatPercentOneDecimal(completionPercent)} ({completedCount} of {PROJECT_STAGES.length} stages completed)
        </span>
      </div>

      {/* Milestone status grid */}
      <h3>Milestones</h3>
      <div className="form-grid" style={{ gap: "0.5rem" }}>
        {stageEntries.map((entry) => (
          <div key={entry.stage} className="form-row">
            <label htmlFor={`ms-${entry.stage}`}>{entry.label}</label>
            <select
              id={`ms-${entry.stage}`}
              value={entry.status}
              onChange={(e) =>
                updateMilestoneStatus(entry.stage, e.target.value as MilestoneStatus)
              }
              className={`status-select ${statusColor(entry.status)}`}
            >
              <option value="PENDING">Pending</option>
              <option value="IN_PROGRESS">In Progress</option>
              <option value="COMPLETED">Completed</option>
            </select>
          </div>
        ))}
      </div>

      {/* Record progress form */}
      <h3>Record Progress Update</h3>
      <form className="form" onSubmit={onSubmit}>
        <div className="form-grid">
          <div className="form-row">
            <label htmlFor="p-stage">Stage</label>
            <select id="p-stage" value={stage} onChange={(e) => setStage(e.target.value as ProjectStage)}>
              {PROJECT_STAGES.map((option) => (
                <option key={option.value} value={option.value}>{option.label}</option>
              ))}
            </select>
          </div>
          <div className="form-row">
            <label htmlFor="p-note">Note (optional)</label>
            <textarea id="p-note" rows={2} maxLength={2000} value={note} onChange={(e) => setNote(e.target.value)} />
          </div>
          <div className="form-row">
            <label htmlFor="p-description">Description of work completed</label>
            <textarea id="p-description" rows={2} maxLength={4000} value={description} onChange={(e) => setDescription(e.target.value)} />
          </div>
          <div className="form-row">
            <label htmlFor="p-activities">Activities or tasks accomplished</label>
            <textarea id="p-activities" rows={2} maxLength={4000} value={activities} onChange={(e) => setActivities(e.target.value)} />
          </div>
          <div className="form-row">
            <label htmlFor="p-milestone">Milestone status</label>
            <select id="p-milestone" value={milestoneStatus} onChange={(e) => setMilestoneStatus(e.target.value as MilestoneStatus)}>
              <option value="PENDING">Pending</option>
              <option value="IN_PROGRESS">In Progress</option>
              <option value="COMPLETED">Completed</option>
            </select>
          </div>
        </div>
        <p className="hint">
          Completion percentage is calculated automatically from your completed milestones —
          only stages marked "Completed" count toward the overall percentage.
        </p>
        <button type="submit" className="btn btn-primary" disabled={busy}>
          Record progress
        </button>
      </form>

      {/* Progress update history */}
      <h3>Update History</h3>
      {history.loading && <Loading />}
      {history.error && <Alert>{history.error}</Alert>}
      {history.data && history.data.length === 0 && <p className="muted">No progress recorded yet.</p>}
      {history.data && history.data.length > 0 && (
        <ul className="timeline">
          {history.data.map((entry) => (
            <li key={entry.id}>
              <div className="row-between">
                <div>
                  <strong>{labelOf(PROJECT_STAGES, entry.stage)}</strong>
                  <span className="muted" style={{ marginLeft: "0.5rem" }}>{milestoneLabel(entry.milestoneStatus ?? "PENDING")}</span>
                </div>
                <span className="muted">{formatDate(entry.createdAt)}</span>
              </div>
              {entry.description && <p>{entry.description}</p>}
              {entry.note && <p className="muted">{entry.note}</p>}
              {entry.activities && (
                <p className="muted"><strong>Activities:</strong> {entry.activities}</p>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
