package com.abittech.platform.project.controller;

import java.util.List;
import java.util.UUID;

import com.abittech.platform.common.response.ApiResponse;
import com.abittech.platform.project.dto.MilestoneResponse;
import com.abittech.platform.project.dto.UpdateMilestoneStatusRequest;
import com.abittech.platform.project.entity.ProjectStage;
import com.abittech.platform.project.service.MilestoneService;
import com.abittech.platform.project.service.ProjectService;
import com.abittech.platform.security.AuthenticatedUser;
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/student/projects/{projectId}/milestones")
public class MilestoneController {

    private final MilestoneService milestoneService;
    private final ProjectService projectService;

    public MilestoneController(MilestoneService milestoneService, ProjectService projectService) {
        this.milestoneService = milestoneService;
        this.projectService = projectService;
    }

    @GetMapping
    public ApiResponse<List<MilestoneResponse>> list(@AuthenticationPrincipal AuthenticatedUser currentUser,
                                                     @PathVariable UUID projectId) {
        projectService.requireOwned(currentUser.id(), projectId);
        return ApiResponse.ok(milestoneService.getMilestones(projectId));
    }

    @PutMapping("/{stage}")
    public ApiResponse<MilestoneResponse> update(@AuthenticationPrincipal AuthenticatedUser currentUser,
                                                 @PathVariable UUID projectId,
                                                 @PathVariable ProjectStage stage,
                                                 @Valid @RequestBody UpdateMilestoneStatusRequest request) {
        projectService.requireOwned(currentUser.id(), projectId);
        return ApiResponse.ok(milestoneService.updateMilestoneStatus(projectId, stage, request));
    }
}
