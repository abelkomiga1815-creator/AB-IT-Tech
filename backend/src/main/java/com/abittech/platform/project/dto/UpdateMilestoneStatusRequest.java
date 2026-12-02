package com.abittech.platform.project.dto;

import com.abittech.platform.project.entity.MilestoneStatus;
import jakarta.validation.constraints.NotNull;

public record UpdateMilestoneStatusRequest(
        @NotNull MilestoneStatus status) {
}
