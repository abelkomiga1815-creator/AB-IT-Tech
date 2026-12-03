package com.abittech.platform.project.service;

import java.util.List;
import java.util.UUID;

import com.abittech.platform.common.exception.ApiException;
import com.abittech.platform.common.exception.ErrorCode;
import com.abittech.platform.common.util.Strings;
import com.abittech.platform.defense.repository.DefenseQuestionRepository;
import com.abittech.platform.document.entity.ProjectDocument;
import com.abittech.platform.document.repository.ProjectDocumentRepository;
import com.abittech.platform.document.service.LocalDocumentStorage;
import com.abittech.platform.project.dto.ProjectData;
import com.abittech.platform.project.dto.ProjectResponse;
import com.abittech.platform.project.dto.UpdateProjectRequest;
import com.abittech.platform.project.entity.Project;
import com.abittech.platform.project.repository.MilestoneRepository;
import com.abittech.platform.project.repository.ProjectProgressRepository;
import com.abittech.platform.project.repository.ProjectRepository;
import com.abittech.platform.research.repository.ResearchAnalysisRepository;
import com.abittech.platform.research.repository.ResearchSourceRepository;
import com.abittech.platform.student.entity.StudentProfile;
import com.abittech.platform.student.repository.StudentProfileRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

/**
 * Student project use cases. Every operation is scoped to the authenticated student: a project that
 * belongs to someone else is reported as not found.
 */
@Service
public class ProjectService {

    private static final Logger log = LoggerFactory.getLogger(ProjectService.class);

    private final ProjectRepository projectRepository;
    private final StudentProfileRepository studentProfileRepository;
    private final MilestoneRepository milestoneRepository;
    private final ProjectProgressRepository progressRepository;
    private final ProjectDocumentRepository documentRepository;
    private final DefenseQuestionRepository defenseQuestionRepository;
    private final ResearchAnalysisRepository analysisRepository;
    private final ResearchSourceRepository sourceRepository;
    private final LocalDocumentStorage documentStorage;

    public ProjectService(ProjectRepository projectRepository, StudentProfileRepository studentProfileRepository,
                          MilestoneRepository milestoneRepository, ProjectProgressRepository progressRepository,
                          ProjectDocumentRepository documentRepository,
                          DefenseQuestionRepository defenseQuestionRepository,
                          ResearchAnalysisRepository analysisRepository,
                          ResearchSourceRepository sourceRepository,
                          LocalDocumentStorage documentStorage) {
        this.projectRepository = projectRepository;
        this.studentProfileRepository = studentProfileRepository;
        this.milestoneRepository = milestoneRepository;
        this.progressRepository = progressRepository;
        this.documentRepository = documentRepository;
        this.defenseQuestionRepository = defenseQuestionRepository;
        this.analysisRepository = analysisRepository;
        this.sourceRepository = sourceRepository;
        this.documentStorage = documentStorage;
    }

    @Transactional
    public ProjectResponse create(UUID userId, ProjectData data) {
        StudentProfile profile = requireProfile(userId);
        Project project = new Project(profile, data.title().trim());
        apply(project, data);
        Project saved = projectRepository.save(project);
        milestoneRepository.saveAll(java.util.Arrays.stream(com.abittech.platform.project.entity.ProjectStage.values())
                .map(stage -> new com.abittech.platform.project.entity.ProjectMilestone(saved, stage,
                        com.abittech.platform.project.entity.MilestoneStatus.PENDING))
                .toList());
        log.info("Project created: projectId={}, userId={}", saved.getId(), userId);
        return ProjectResponse.from(saved);
    }

    @Transactional(readOnly = true)
    public List<ProjectResponse> list(UUID userId) {
        StudentProfile profile = requireProfile(userId);
        return projectRepository.findByStudentProfileIdOrderByCreatedAtDesc(profile.getId()).stream()
                .map(ProjectResponse::from)
                .toList();
    }

    @Transactional(readOnly = true)
    public ProjectResponse get(UUID userId, UUID projectId) {
        return ProjectResponse.from(requireOwned(userId, projectId));
    }

    @Transactional
    public ProjectResponse update(UUID userId, UUID projectId, UpdateProjectRequest request) {
        Project project = requireOwned(userId, projectId);
        project.setTitle(request.title().trim());
        apply(project, request);
        project.setStatus(request.status());
        Project saved = projectRepository.saveAndFlush(project);
        log.info("Project updated: projectId={}, userId={}", projectId, userId);
        return ProjectResponse.from(saved);
    }

    /**
     * Permanently deletes one of the student's own projects and every record that belongs to it.
     * All project children use {@code ON DELETE RESTRICT}, so they are removed explicitly, in one
     * transaction, before the project row. Uploaded files are deleted only after the transaction
     * commits so a rollback never loses files while their metadata still exists.
     */
    @Transactional
    public void delete(UUID userId, UUID projectId) {
        Project project = requireOwned(userId, projectId);
        UUID id = project.getId();

        List<String> storageKeys = documentRepository.findByProjectIdOrderByCreatedAtDesc(id).stream()
                .map(ProjectDocument::getStorageKey)
                .toList();

        analysisRepository.deleteAll(analysisRepository.findByProjectIdOrderByCreatedAtDesc(id));
        sourceRepository.deleteAll(sourceRepository.findByProjectIdOrderByCreatedAtDesc(id));
        defenseQuestionRepository.deleteAll(defenseQuestionRepository.findByProjectIdOrderByCreatedAtAsc(id));
        progressRepository.deleteAll(progressRepository.findByProjectIdOrderByCreatedAtDesc(id));
        milestoneRepository.deleteAll(milestoneRepository.findByProjectId(id));
        documentRepository.deleteAll(documentRepository.findByProjectIdOrderByCreatedAtDesc(id));
        projectRepository.flush();   // flush child deletes before removing their parent

        projectRepository.delete(project);
        projectRepository.flush();
        deleteFilesAfterCommit(storageKeys);
        log.info("Project deleted: projectId={}, userId={}, documents={}", id, userId, storageKeys.size());
    }

    /**
     * Loads a project only if it belongs to the given user's student profile. Used by the progress,
     * document and defense services so ownership is checked in exactly one place.
     * Must be called inside a transaction (all callers are).
     *
     * @throws ApiException {@code STUDENT_PROFILE_NOT_FOUND} or {@code PROJECT_NOT_FOUND}
     */
    @Transactional(readOnly = true)
    public Project requireOwned(UUID userId, UUID projectId) {
        StudentProfile profile = requireProfile(userId);
        return projectRepository.findByIdAndStudentProfileId(projectId, profile.getId())
                .orElseThrow(() -> new ApiException(ErrorCode.PROJECT_NOT_FOUND));
    }

    private StudentProfile requireProfile(UUID userId) {
        return studentProfileRepository.findByUserId(userId)
                .orElseThrow(() -> new ApiException(ErrorCode.STUDENT_PROFILE_NOT_FOUND));
    }

    private void deleteFilesAfterCommit(List<String> storageKeys) {
        if (storageKeys.isEmpty()) {
            return;
        }
        Runnable deleteFiles = () -> storageKeys.forEach(documentStorage::delete);
        if (TransactionSynchronizationManager.isSynchronizationActive()) {
            TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    deleteFiles.run();
                }
            });
        } else {
            deleteFiles.run();
        }
    }

    private void apply(Project project, ProjectData data) {
        project.setDescription(Strings.trimToNull(data.description()));
        project.setResearchArea(Strings.trimToNull(data.researchArea()));
        project.setSupervisorName(Strings.trimToNull(data.supervisorName()));
        project.setDeadline(data.deadline());
    }
}
