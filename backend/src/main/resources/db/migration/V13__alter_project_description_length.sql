-- V13: widen project description column from VARCHAR(4000) to VARCHAR(5000).
-- The AI service and research service both accept descriptions up to 5000 characters
-- (matching the AI service Pydantic model's max_length=5000), but the database column
-- was defined at 4000 in V8. Widening the column allows descriptions of up to 5000
-- characters to be persisted without truncation or error. This is a safe, backward
-- compatible change: existing rows are preserved and no data is truncated.
ALTER TABLE projects ALTER COLUMN description TYPE VARCHAR(5000);
