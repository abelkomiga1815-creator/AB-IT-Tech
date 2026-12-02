package com.abittech.platform.project.service;

import java.util.List;
import java.util.UUID;

import com.abittech.platform.common.exception.ApiException;
import com.abittech.platform.common.exception.ErrorCode;
import com.abittech.platform.common.util.Strings;
import com.abittech.platform.project.dto.AddProgressRequest;
import com.abittech.platform.project.dto.ProgressResponse;
import com.abittech.platform.project.entity.MilestoneStatus;
import com.abittech.platform.project.entity.Project;
import com.abittech.platform.project.entity.ProjectProgress;
import com.abittech.platform.project.repository.MilestoneRepository;
import com.abittech.platform.project.repository.ProjectProgressRepository;
import com.abittech.platform.project.repository.ProjectRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/**
 * Progress tracking: an append-only history per project. The newest entry also updates the
 * project's current stage. The overall completion percentage is derived authoritatively from
 * milestones (see {@link MilestoneService}), never from the client-supplied percent.
 */
@Service
public class ProjectProgressService {

    private static final Logger log = LoggerFactory.getLogger(ProjectProgressService.class);

    private final ProjectService projectService;
    private final ProjectRepository projectRepository;
    private final ProjectProgressRepository progressRepository;
    private final MilestoneService milestoneService;
    private final MilestoneRepository milestoneRepository;

    public ProjectProgressService(ProjectService projectService,
                                  ProjectRepository projectRepository,
                                  ProjectProgressRepository progressRepository,
                                  MilestoneService milestoneService,
                                  MilestoneRepository milestoneRepository) {
        this.projectService = projectService;
        this.projectRepository = projectRepository;
        this.progressRepository = progressRepository;
        this.milestoneService = milestoneService;
        this.milestoneRepository = milestoneRepository;
    }

    @Transactional
    public ProgressResponse add(UUID userId, UUID projectId, AddProgressRequest request) {
        Project project = projectService.requireOwned(userId, projectId);

        if (request.stage() == null) {
            throw new ApiException(ErrorCode.BAD_REQUEST);
        }
        if (request.percentComplete() == null || request.percentComplete() < 0 || request.percentComplete() > 100) {
            throw new ApiException(ErrorCode.VALIDATION_ERROR);
        }

        MilestoneStatus milestoneStatus = request.milestoneStatus() != null
                ? request.milestoneStatus()
                : MilestoneStatus.PENDING;

        ProjectProgress saved = progressRepository.save(new ProjectProgress(
                project, request.stage(), request.percentComplete(),
                Strings.trimToNull(request.note()),
                Strings.trimToNull(request.description()),
                Strings.trimToNull(request.activities()),
                milestoneStatus));

        // If the progress update carries a milestone status, persist it as the milestone.
        if (request.milestoneStatus() != null) {
            milestoneService.updateMilestoneStatus(projectId, request.stage(),
                    new com.abittech.platform.project.dto.UpdateMilestoneStatusRequest(request.milestoneStatus()));
        }

        // Recalculate completion from milestones (authoritative) and mirror onto the project.
        double completion = milestoneService.calculateCompletionPercentage(projectId);
        project.recordProgress(request.stage(), (int) Math.round(completion));
        projectRepository.saveAndFlush(project);

        log.info("Progress recorded: projectId={}, stage={}, percent={}, completion={}",
                projectId, request.stage(), request.percentComplete(), completion);
        return ProgressResponse.from(saved);
    }

    @Transactional(readOnly = true)
    public List<ProgressResponse> history(UUID userId, UUID projectId) {
        Project project = projectService.requireOwned(userId, projectId);
        return progressRepository.findByProjectIdOrderByCreatedAtDesc(project.getId()).stream()
                .map(ProgressResponse::from)
                .toList();
    }
}
