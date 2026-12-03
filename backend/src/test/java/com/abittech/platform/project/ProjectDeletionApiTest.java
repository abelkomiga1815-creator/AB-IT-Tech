package com.abittech.platform.project;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import com.abittech.platform.document.entity.ProjectDocument;
import com.abittech.platform.document.repository.ProjectDocumentRepository;
import com.abittech.platform.document.service.LocalDocumentStorage;
import com.abittech.platform.project.entity.Project;
import com.abittech.platform.project.repository.ProjectRepository;
import com.abittech.platform.support.IntegrationTestBase;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;

class ProjectDeletionApiTest extends IntegrationTestBase {

    private static final String URL = "/api/v1/student/projects";
    private static final List<String> PROJECT_CHILD_TABLES = List.of(
            "research_analyses", "research_sources", "defense_questions",
            "project_progress", "project_milestones", "project_documents");

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private ProjectDocumentRepository documentRepository;

    @Autowired
    private LocalDocumentStorage storage;

    @MockitoSpyBean
    private ProjectRepository projectRepository;

    private String insertAnalysis(String projectId) {
        UUID id = UUID.randomUUID();
        jdbc.update("INSERT INTO research_analyses (id, project_id, project_title, similarity_level, papers_found, report_json) "
                + "VALUES (?, ?, 'Analysis', 'low', 0, '{}')", id, UUID.fromString(projectId));
        return id.toString();
    }

    private long count(String table, String projectId) {
        Long count = jdbc.queryForObject("SELECT COUNT(*) FROM " + table + " WHERE project_id = ?",
                Long.class, UUID.fromString(projectId));
        return count == null ? 0 : count;
    }

    private void addDependents(String projectId, String token) throws Exception {
        insertAnalysis(projectId);
        send(HttpMethod.POST, URL + "/" + projectId + "/progress", token,
                Map.of("stage", "PROPOSAL", "percentComplete", 10, "milestoneStatus", "IN_PROGRESS"))
                .andExpect(status().isCreated());
        send(HttpMethod.POST, URL + "/" + projectId + "/defense-questions", token,
                Map.of("question", "Why this topic?", "category", "GENERAL"))
                .andExpect(status().isCreated());
        send(HttpMethod.POST, URL + "/" + projectId + "/research/sources", token,
                Map.of("title", "A saved paper"))
                .andExpect(status().isCreated());
    }

    private String uploadDocument(String projectId, String token) throws Exception {
        MockMultipartFile file = new MockMultipartFile("file", "notes.txt", "text/plain",
                "hello".getBytes(StandardCharsets.UTF_8));
        mockMvc.perform(multipart(URL + "/" + projectId + "/documents")
                        .file(file)
                        .param("type", "OTHER")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + token))
                .andExpect(status().isCreated());
        List<ProjectDocument> documents = documentRepository.findByProjectIdOrderByCreatedAtDesc(UUID.fromString(projectId));
        assertThat(documents).hasSize(1);
        return documents.get(0).getStorageKey();
    }

    @Test
    void ownerCanPermanentlyDeleteAProjectAndAllItsRecords() throws Exception {
        Account student = createStudentWithProfile();
        String projectId = createProject(student, "Project to delete");
        String otherProjectId = createProject(student, "Project to keep");
        addDependents(projectId, student.token());
        String otherAnalysis = insertAnalysis(otherProjectId);
        String storageKey = uploadDocument(projectId, student.token());
        assertThat(storage.load(storageKey)).isNotNull();

        send(HttpMethod.DELETE, URL + "/" + projectId, student.token(), null)
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.success").value(true));

        send(HttpMethod.GET, URL + "/" + projectId, student.token(), null)
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value("PROJECT_NOT_FOUND"));
        send(HttpMethod.GET, URL, student.token(), null)
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(1))
                .andExpect(jsonPath("$.data[0].id").value(otherProjectId));

        for (String table : PROJECT_CHILD_TABLES) {
            assertThat(count(table, projectId)).as("rows left in %s", table).isZero();
        }
        assertThat(storage.load(storageKey)).as("uploaded file removed").isNull();

        // The other project and its analysis are untouched.
        send(HttpMethod.GET, URL + "/" + otherProjectId, student.token(), null).andExpect(status().isOk());
        send(HttpMethod.GET, URL + "/" + otherProjectId + "/research/analyses/" + otherAnalysis, student.token(), null)
                .andExpect(status().isOk());
    }

    @Test
    void anotherStudentCannotDeleteTheProject() throws Exception {
        Account owner = createStudentWithProfile();
        Account other = createStudentWithProfile();
        String projectId = createProject(owner, "Owner private project");
        insertAnalysis(projectId);

        send(HttpMethod.DELETE, URL + "/" + projectId, other.token(), null)
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value("PROJECT_NOT_FOUND"));

        send(HttpMethod.GET, URL + "/" + projectId, owner.token(), null)
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.title").value("Owner private project"));
        assertThat(count("research_analyses", projectId)).isEqualTo(1);
    }

    @Test
    void deletingAnUnknownProjectReturnsNotFound() throws Exception {
        Account student = createStudentWithProfile();

        send(HttpMethod.DELETE, URL + "/" + UUID.randomUUID(), student.token(), null)
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value("PROJECT_NOT_FOUND"));
    }

    @Test
    void projectDeletionRequiresTheStudentRoleAndAuthentication() throws Exception {
        Account customer = createCustomerWithProfile();
        String anyProject = UUID.randomUUID().toString();

        send(HttpMethod.DELETE, URL + "/" + anyProject, customer.token(), null)
                .andExpect(status().isForbidden());
        send(HttpMethod.DELETE, URL + "/" + anyProject, null, null)
                .andExpect(status().isUnauthorized());
    }

    @Test
    void aFailedDeletionRollsBackEveryChange() throws Exception {
        Account student = createStudentWithProfile();
        String projectId = createProject(student, "Rollback project");
        insertAnalysis(projectId);

        doThrow(new IllegalStateException("simulated database failure"))
                .when(projectRepository).delete(any(Project.class));

        send(HttpMethod.DELETE, URL + "/" + projectId, student.token(), null)
                .andExpect(status().isInternalServerError())
                .andExpect(jsonPath("$.code").value("INTERNAL_ERROR"));

        // The transaction rolled back: the project and its children are still there.
        send(HttpMethod.GET, URL + "/" + projectId, student.token(), null).andExpect(status().isOk());
        assertThat(count("research_analyses", projectId)).isEqualTo(1);
        assertThat(count("project_milestones", projectId)).isEqualTo(9);
    }
}
