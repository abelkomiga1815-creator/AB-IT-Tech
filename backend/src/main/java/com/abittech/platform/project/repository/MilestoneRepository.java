package com.abittech.platform.project.repository;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

import com.abittech.platform.project.entity.ProjectMilestone;
import com.abittech.platform.project.entity.ProjectStage;
import org.springframework.data.jpa.repository.JpaRepository;

public interface MilestoneRepository extends JpaRepository<ProjectMilestone, UUID> {

    List<ProjectMilestone> findByProjectId(UUID projectId);

    long countByProjectId(UUID projectId);

    Optional<ProjectMilestone> findByProjectIdAndStage(UUID projectId, ProjectStage stage);

    boolean existsByProjectIdAndStage(UUID projectId, ProjectStage stage);
}
