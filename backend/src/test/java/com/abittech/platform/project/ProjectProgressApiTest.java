package com.abittech.platform.project;

import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.Map;
import java.util.UUID;

import com.abittech.platform.support.IntegrationTestBase;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;

class ProjectProgressApiTest extends IntegrationTestBase {

    private String progressUrl(String projectId) {
        return "/api/v1/student/projects/" + projectId + "/progress";
    }

    private String milestonesUrl(String projectId) {
        return "/api/v1/student/projects/" + projectId + "/milestones";
    }

    @Test
    void newProjectStartsAtZeroPercent() throws Exception {
        Account student = createStudentWithProfile();
        String project = createProject(student, "New project");

        send(HttpMethod.GET, "/api/v1/student/projects/" + project, student.token(), null)
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.progressPercent").value(0));
    }

    @Test
    void progressUpdatesAreRecordedAndMirroredOnTheProject() throws Exception {
        Account student = createStudentWithProfile();
        String project = createProject(student, "Progress project");

        send(HttpMethod.POST, progressUrl(project), student.token(),
                Map.of("stage", "LITERATURE_REVIEW", "percentComplete", 40, "note", "  Read 12 papers ",
                        "milestoneStatus", "COMPLETED"))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.data.stage").value("LITERATURE_REVIEW"))
                .andExpect(jsonPath("$.data.percentComplete").value(40))
                .andExpect(jsonPath("$.data.note").value("Read 12 papers"))
                .andExpect(jsonPath("$.data.milestoneStatus").value("COMPLETED"));
        send(HttpMethod.POST, progressUrl(project), student.token(),
                Map.of("stage", "WRITING", "percentComplete", 75, "milestoneStatus", "COMPLETED"))
                .andExpect(status().isCreated());

        // Completion is derived from milestones: 2 completed / 9 stages = 22.2% -> 22
        send(HttpMethod.GET, "/api/v1/student/projects/" + project, student.token(), null)
                .andExpect(jsonPath("$.data.currentStage").value("WRITING"))
                .andExpect(jsonPath("$.data.progressPercent").value(22));
        send(HttpMethod.GET, progressUrl(project), student.token(), null)
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(2))
                .andExpect(jsonPath("$.data[0].stage").value("WRITING"))   // newest first
                .andExpect(jsonPath("$.data[1].stage").value("LITERATURE_REVIEW"));
    }

    @Test
    void completionIsCalculatedFromCompletedMilestones() throws Exception {
        Account student = createStudentWithProfile();
        String project = createProject(student, "Completion project");

        // Complete 1 stage → 11.1% -> 11
        send(HttpMethod.POST, progressUrl(project), student.token(),
                Map.of("stage", "TOPIC_SELECTION", "percentComplete", 10, "milestoneStatus", "COMPLETED"))
                .andExpect(status().isCreated());
        send(HttpMethod.GET, "/api/v1/student/projects/" + project, student.token(), null)
                .andExpect(jsonPath("$.data.progressPercent").value(11));

        // Complete 5 stages total → 55.6% -> 56
        for (String stage : new String[]{"PROPOSAL", "LITERATURE_REVIEW", "METHODOLOGY", "IMPLEMENTATION"}) {
            send(HttpMethod.POST, progressUrl(project), student.token(),
                    Map.of("stage", stage, "percentComplete", 50, "milestoneStatus", "COMPLETED"))
                    .andExpect(status().isCreated());
        }
        send(HttpMethod.GET, "/api/v1/student/projects/" + project, student.token(), null)
                .andExpect(jsonPath("$.data.progressPercent").value(56));

        // Complete all 9 stages → 100%
        for (String stage : new String[]{"WRITING", "REVIEW", "DEFENSE_PREPARATION", "SUBMISSION"}) {
            send(HttpMethod.POST, progressUrl(project), student.token(),
                    Map.of("stage", stage, "percentComplete", 100, "milestoneStatus", "COMPLETED"))
                    .andExpect(status().isCreated());
        }
        send(HttpMethod.GET, "/api/v1/student/projects/" + project, student.token(), null)
                .andExpect(jsonPath("$.data.progressPercent").value(100));
    }

    @Test
    void reopeningCompletedMilestoneDecreasesPercentage() throws Exception {
        Account student = createStudentWithProfile();
        String project = createProject(student, "Reopen project");

        send(HttpMethod.POST, progressUrl(project), student.token(),
                Map.of("stage", "PROPOSAL", "percentComplete", 10, "milestoneStatus", "COMPLETED"))
                .andExpect(status().isCreated());
        send(HttpMethod.GET, "/api/v1/student/projects/" + project, student.token(), null)
                .andExpect(jsonPath("$.data.progressPercent").value(11));

        // Reopen the milestone (set back to IN_PROGRESS)
        send(HttpMethod.PUT, milestonesUrl(project) + "/PROPOSAL", student.token(),
                Map.of("status", "IN_PROGRESS"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.status").value("IN_PROGRESS"));

        // Completion should drop back to 0%
        send(HttpMethod.GET, "/api/v1/student/projects/" + project, student.token(), null)
                .andExpect(jsonPath("$.data.progressPercent").value(0));
    }

    @Test
    void progressIsValidated() throws Exception {
        Account student = createStudentWithProfile();
        String project = createProject(student, "Validation project");

        send(HttpMethod.POST, progressUrl(project), student.token(),
                Map.of("stage", "WRITING", "percentComplete", 101))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("VALIDATION_ERROR"));
        send(HttpMethod.POST, progressUrl(project), student.token(), Map.of("stage", "WRITING"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("VALIDATION_ERROR"));
        send(HttpMethod.POST, progressUrl(project), student.token(),
                Map.of("stage", "DANCING", "percentComplete", 10))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("BAD_REQUEST"));
    }

    @Test
    void milestoneStatusCanBeUpdated() throws Exception {
        Account student = createStudentWithProfile();
        String project = createProject(student, "Milestone project");

        send(HttpMethod.PUT, milestonesUrl(project) + "/PROPOSAL", student.token(),
                Map.of("status", "IN_PROGRESS"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.stage").value("PROPOSAL"))
                .andExpect(jsonPath("$.data.status").value("IN_PROGRESS"));

        send(HttpMethod.PUT, milestonesUrl(project) + "/PROPOSAL", student.token(),
                Map.of("status", "COMPLETED"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.status").value("COMPLETED"));

        // Completion should now be 11.1% -> 11
        send(HttpMethod.GET, "/api/v1/student/projects/" + project, student.token(), null)
                .andExpect(jsonPath("$.data.progressPercent").value(11));
    }

    @Test
    void allMilestonesAreListed() throws Exception {
        Account student = createStudentWithProfile();
        String project = createProject(student, "List milestones project");

        send(HttpMethod.GET, milestonesUrl(project), student.token(), null)
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(9))
                .andExpect(jsonPath("$.data[0].stage").value("TOPIC_SELECTION"))
                .andExpect(jsonPath("$.data[0].status").value("PENDING"))
                .andExpect(jsonPath("$.data[8].stage").value("SUBMISSION"))
                .andExpect(jsonPath("$.data[8].status").value("PENDING"));
    }

    @Test
    void anotherStudentCannotReadOrAddProgress() throws Exception {
        Account owner = createStudentWithProfile();
        Account other = createStudentWithProfile();
        String project = createProject(owner, "Owner project");
        send(HttpMethod.POST, progressUrl(project), owner.token(),
                Map.of("stage", "PROPOSAL", "percentComplete", 20, "milestoneStatus", "COMPLETED"))
                .andExpect(status().isCreated());

        send(HttpMethod.GET, progressUrl(project), other.token(), null)
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value("PROJECT_NOT_FOUND"));
        send(HttpMethod.POST, progressUrl(project), other.token(),
                Map.of("stage", "SUBMISSION", "percentComplete", 100, "milestoneStatus", "COMPLETED"))
                .andExpect(status().isNotFound());
        send(HttpMethod.PUT, milestonesUrl(project) + "/SUBMISSION", other.token(),
                Map.of("status", "COMPLETED"))
                .andExpect(status().isNotFound());

        send(HttpMethod.GET, "/api/v1/student/projects/" + project, owner.token(), null)
                .andExpect(jsonPath("$.data.currentStage").value("PROPOSAL"))
                .andExpect(jsonPath("$.data.progressPercent").value(11));
    }

    @Test
    void unknownProjectAndMissingAuthenticationAreRejected() throws Exception {
        Account student = createStudentWithProfile();

        send(HttpMethod.GET, progressUrl(UUID.randomUUID().toString()), student.token(), null)
                .andExpect(status().isNotFound());
        send(HttpMethod.GET, progressUrl(UUID.randomUUID().toString()), null, null)
                .andExpect(status().isUnauthorized());
        send(HttpMethod.GET, milestonesUrl(UUID.randomUUID().toString()), student.token(), null)
                .andExpect(status().isNotFound());
    }
}
