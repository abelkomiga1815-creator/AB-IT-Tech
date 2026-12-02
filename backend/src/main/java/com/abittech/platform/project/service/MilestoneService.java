package com.abittech.platform.project.service;

import java.util.List;
import java.util.UUID;
import java.util.stream.Collectors;

import com.abittech.platform.common.exception.ApiException;
import com.abittech.platform.common.exception.ErrorCode;
import com.abittech.platform.project.dto.MilestoneResponse;
import com.abittech.platform.project.dto.UpdateMilestoneStatusRequest;
import com.abittech.platform.project.entity.MilestoneStatus;
import com.abittech.platform.project.entity.Project;
import com.abittech.platform.project.entity.ProjectMilestone;
import com.abittech.platform.project.entity.ProjectStage;
import com.abittech.platform.project.repository.MilestoneRepository;
import com.abittech.platform.project.repository.ProjectRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

/**
 * Milestone management: each project has one milestone per stage (Pending, In Progress,
 * Completed). The overall completion percentage is derived authoritatively from the
 * milestones: (completed stages / total stages) x 100.
 */
@Service
public class MilestoneService {

    private static final Logger log = LoggerFactory.getLogger(MilestoneService.class);

    private static final int TOTAL_STAGES = ProjectStage.values().length;

    private final MilestoneRepository milestoneRepository;
    private final ProjectRepository projectRepository;

    public MilestoneService(MilestoneRepository milestoneRepository, ProjectRepository projectRepository) {
        this.milestoneRepository = milestoneRepository;
        this.projectRepository = projectRepository;
    }

    /**
     * Ensures all nine milestones exist for the given project. Idempotent: safe to call
     * multiple times and for projects created before milestones were introduced.
     * Creates missing milestones as PENDING without duplicating existing ones.
     */
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void ensureMilestonesInitialized(UUID projectId) {
        long existingCount = milestoneRepository.countByProjectId(projectId);
        if (existingCount >= TOTAL_STAGES) {
            return;
        }
        Project project = projectRepository.findById(projectId)
                .orElseThrow(() -> new ApiException(ErrorCode.PROJECT_NOT_FOUND));
        List<ProjectMilestone> missing = java.util.Arrays.stream(ProjectStage.values())
                .filter(stage -> !milestoneRepository.existsByProjectIdAndStage(projectId, stage))
                .map(stage -> new ProjectMilestone(project, stage, MilestoneStatus.PENDING))
                .toList();
        if (!missing.isEmpty()) {
            milestoneRepository.saveAll(missing);
            log.info("Initialized {} missing milestones for projectId={}", missing.size(), projectId);
        }
    }

    /**
     * Creates a PENDING milestone for every stage of the given project. Called when a
     * new project is created.
     */
    @Transactional
    public void initializeMilestones(Project project) {
        List<ProjectMilestone> milestones = java.util.Arrays.stream(ProjectStage.values())
                .map(stage -> new ProjectMilestone(project, stage, MilestoneStatus.PENDING))
                .toList();
        milestoneRepository.saveAll(milestones);
        log.info("Initialized {} milestones for projectId={}", milestones.size(), project.getId());
    }

    /**
     * Returns all milestones for a project, ordered by stage (natural enum order).
     * Ensures milestones exist first so existing projects are handled gracefully.
     */
    @Transactional(readOnly = true)
    public List<MilestoneResponse> getMilestones(UUID projectId) {
        ensureMilestonesInitialized(projectId);
        return milestoneRepository.findByProjectId(projectId).stream()
                .sorted((a, b) -> Integer.compare(a.getStage().ordinal(), b.getStage().ordinal()))
                .map(MilestoneResponse::from)
                .collect(Collectors.toList());
    }

    /**
     * Updates the status of a single milestone. Validates that the milestone exists and
     * belongs to the project. Recalculates the project's completion percentage.
     */
    @Transactional
    public MilestoneResponse updateMilestoneStatus(UUID projectId, ProjectStage stage,
                                                   UpdateMilestoneStatusRequest request) {
        ensureMilestonesInitialized(projectId);
        ProjectMilestone milestone = milestoneRepository.findByProjectIdAndStage(projectId, stage)
                .orElseThrow(() -> new ApiException(ErrorCode.MILESTONE_NOT_FOUND));
        milestone.setStatus(request.status());
        ProjectMilestone saved = milestoneRepository.saveAndFlush(milestone);

        // Recalculate completion from milestones and mirror onto the project.
        double completion = calculateCompletionPercentage(projectId);
        Project project = projectRepository.findById(projectId)
                .orElseThrow(() -> new ApiException(ErrorCode.PROJECT_NOT_FOUND));
        project.recordProgress(stage, (int) Math.round(completion));
        projectRepository.saveAndFlush(project);

        log.info("Milestone updated: projectId={}, stage={}, status={}, completion={}",
                projectId, stage, request.status(), completion);
        return MilestoneResponse.from(saved);
    }

    /**
     * Calculates the overall completion percentage from completed milestones.
     * Result is rounded to one decimal place and capped at 100%.
     */
    @Transactional(readOnly = true)
    public double calculateCompletionPercentage(UUID projectId) {
        ensureMilestonesInitialized(projectId);
        List<ProjectMilestone> milestones = milestoneRepository.findByProjectId(projectId);
        if (milestones.isEmpty()) {
            return 0.0;
        }
        long completed = milestones.stream()
                .filter(m -> m.getStatus() == MilestoneStatus.COMPLETED)
                .count();
        double percentage = (double) completed / TOTAL_STAGES * 100.0;
        return Math.min(100.0, Math.round(percentage * 10.0) / 10.0);
    }

    /**
     * Returns the number of completed stages for a project.
     */
    @Transactional(readOnly = true)
    public long completedStageCount(UUID projectId) {
        ensureMilestonesInitialized(projectId);
        return milestoneRepository.findByProjectId(projectId).stream()
                .filter(m -> m.getStatus() == MilestoneStatus.COMPLETED)
                .count();
    }

    /**
     * Returns the total number of stages (always 9).
     */
    public int totalStageCount() {
        return TOTAL_STAGES;
    }
}
