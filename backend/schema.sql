BEGIN;
CREATE TABLE IF NOT EXISTS repositories (
    github_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    language TEXT,
    url TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS repository_snapshots (
    repository_id BIGINT NOT NULL REFERENCES repositories(github_id),
    collected_at TIMESTAMPTZ NOT NULL,
    stars INTEGER NOT NULL CHECK (stars >= 0),
    forks INTEGER NOT NULL CHECK (forks >= 0),
    open_issues INTEGER NOT NULL CHECK (open_issues >= 0),
    PRIMARY KEY (repository_id, collected_at)
);
CREATE TABLE IF NOT EXISTS issues (
    github_id BIGINT PRIMARY KEY,
    repository_id BIGINT NOT NULL REFERENCES repositories(github_id),
    number INTEGER NOT NULL,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    collected_at TIMESTAMPTZ NOT NULL,
    response_within_7d BOOLEAN NOT NULL,
    first_team_response_at TIMESTAMPTZ,
    UNIQUE (repository_id, number)
);
CREATE TABLE IF NOT EXISTS issue_comments (
    github_id BIGINT PRIMARY KEY,
    issue_id BIGINT NOT NULL REFERENCES issues(github_id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL,
    author_association TEXT NOT NULL,
    counts_as_team_response BOOLEAN NOT NULL
);
CREATE TABLE IF NOT EXISTS collection_runs (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ,
    status TEXT NOT NULL CHECK (status IN ('running','completed','failed')),
    issues_saved INTEGER NOT NULL DEFAULT 0,
    issues_skipped INTEGER NOT NULL DEFAULT 0,
    error TEXT
);
CREATE INDEX IF NOT EXISTS issues_created_idx ON issues(created_at);
CREATE INDEX IF NOT EXISTS comments_issue_idx ON issue_comments(issue_id);
COMMIT;
