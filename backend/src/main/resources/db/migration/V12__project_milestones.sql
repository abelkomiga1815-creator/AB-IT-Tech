-- V12: project milestones for automatic completion calculation.
-- Each project has one milestone per stage (unique on project_id + stage).
-- The milestone status (PENDING / IN_PROGRESS / COMPLETED) is the authoritative
-- source for the overall completion percentage.
-- Also extends project_progress with description, activities and milestone_status.

CREATE TABLE project_milestones (
    id               UUID                     PRIMARY KEY,
    project_id       UUID                     NOT NULL,
    stage            VARCHAR(30)              NOT NULL,
    status           VARCHAR(20)              NOT NULL DEFAULT 'PENDING',
    created_at       TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at       TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_project_milestones_project FOREIGN KEY (project_id)
        REFERENCES projects (id) ON DELETE RESTRICT,
    CONSTRAINT ck_project_milestones_stage CHECK (stage IN
        ('TOPIC_SELECTION', 'PROPOSAL', 'LITERATURE_REVIEW', 'METHODOLOGY', 'IMPLEMENTATION',
         'WRITING', 'REVIEW', 'DEFENSE_PREPARATION', 'SUBMISSION')),
    CONSTRAINT ck_project_milestones_status CHECK (status IN ('PENDING', 'IN_PROGRESS', 'COMPLETED')),
    CONSTRAINT uk_project_milestones_project_stage UNIQUE (project_id, stage)
);

CREATE INDEX idx_project_milestones_project ON project_milestones (project_id, stage);

ALTER TABLE project_progress ADD COLUMN description VARCHAR(4000);
ALTER TABLE project_progress ADD COLUMN activities VARCHAR(4000);
ALTER TABLE project_progress ADD COLUMN milestone_status VARCHAR(20);

ALTER TABLE project_progress
    ADD CONSTRAINT ck_project_progress_milestone_status CHECK (milestone_status IS NULL OR milestone_status IN
        ('PENDING', 'IN_PROGRESS', 'COMPLETED'));
