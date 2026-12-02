package com.abittech.platform.project.dto;

import java.time.Instant;
import java.util.UUID;

import com.abittech.platform.project.entity.MilestoneStatus;
import com.abittech.platform.project.entity.ProjectMilestone;
import com.abittech.platform.project.entity.ProjectStage;

public record MilestoneResponse(UUID id, ProjectStage stage, MilestoneStatus status,
                                Instant createdAt, Instant updatedAt) {

    public static MilestoneResponse from(ProjectMilestone milestone) {
        return new MilestoneResponse(milestone.getId(), milestone.getStage(), milestone.getStatus(),
                milestone.getCreatedAt(), milestone.getUpdatedAt());
    }
}
