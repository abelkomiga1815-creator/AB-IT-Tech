package com.abittech.platform.project.entity;

import com.abittech.platform.common.persistence.AuditedEntity;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;

/**
 * A milestone for a project stage. Each project has exactly one milestone per stage
 * (enforced by a unique constraint on project_id + stage). The milestone status is the
 * authoritative source for the overall completion percentage: only COMPLETED milestones
 * count.
 */
@Entity
@Table(name = "project_milestones",
       uniqueConstraints = @UniqueConstraint(columnNames = {"project_id", "stage"}))
public class ProjectMilestone extends AuditedEntity {

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "project_id", nullable = false, updatable = false)
    private Project project;

    @Enumerated(EnumType.STRING)
    @Column(name = "stage", nullable = false, length = 30)
    private ProjectStage stage;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private MilestoneStatus status = MilestoneStatus.PENDING;

    protected ProjectMilestone() {
        // required by JPA
    }

    public ProjectMilestone(Project project, ProjectStage stage, MilestoneStatus status) {
        this.project = project;
        this.stage = stage;
        this.status = status;
    }

    public Project getProject() {
        return project;
    }

    public ProjectStage getStage() {
        return stage;
    }

    public MilestoneStatus getStatus() {
        return status;
    }

    public void setStatus(MilestoneStatus status) {
        this.status = status;
    }
}
