from alembic import op

revision = "0001_application"
down_revision = None
branch_labels = None
depends_on = None

SCHEMA = """
CREATE TABLE app_groups (id text PRIMARY KEY, label text NOT NULL);
CREATE TABLE app_users (
    id text PRIMARY KEY, role text NOT NULL, password_hash text NOT NULL,
    active boolean NOT NULL DEFAULT true
);
CREATE TABLE memberships (
    user_id text REFERENCES app_users, group_id text REFERENCES app_groups,
    PRIMARY KEY (user_id, group_id)
);
CREATE TABLE sessions (
    digest text PRIMARY KEY, user_id text NOT NULL REFERENCES app_users,
    expires timestamptz NOT NULL
);
CREATE TABLE equipment (id text PRIMARY KEY, family text NOT NULL, model text NOT NULL);
CREATE TABLE equipment_acl (
    equipment_id text REFERENCES equipment, group_id text REFERENCES app_groups,
    PRIMARY KEY (equipment_id, group_id)
);
CREATE TABLE interventions (
    id text PRIMARY KEY, equipment_id text NOT NULL REFERENCES equipment,
    date date NOT NULL, status text NOT NULL, description text NOT NULL
);
CREATE TABLE requests (
    id uuid PRIMARY KEY, trace_id uuid NOT NULL UNIQUE,
    user_id text NOT NULL REFERENCES app_users,
    equipment_id text REFERENCES equipment, input jsonb NOT NULL,
    state text NOT NULL DEFAULT 'running', response jsonb, history jsonb,
    mcp_calls integer NOT NULL DEFAULT 0 CHECK (mcp_calls BETWEEN 0 AND 3),
    model_calls integer NOT NULL DEFAULT 0 CHECK (model_calls BETWEEN 0 AND 6),
    remaining_ms integer NOT NULL DEFAULT 60000,
    deadline timestamptz DEFAULT (clock_timestamp() + interval '60 seconds'),
    created timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE drafts (
    id uuid PRIMARY KEY, request_id uuid NOT NULL UNIQUE REFERENCES requests,
    equipment_id text NOT NULL REFERENCES equipment,
    title text NOT NULL, description text NOT NULL, version integer NOT NULL,
    hash text NOT NULL, idempotency_key uuid NOT NULL UNIQUE
);
CREATE TABLE approvals (
    id uuid PRIMARY KEY, draft_id uuid NOT NULL REFERENCES drafts,
    user_id text NOT NULL REFERENCES app_users, token_digest text NOT NULL UNIQUE,
    draft_hash text NOT NULL, permission text NOT NULL DEFAULT 'ticket:create',
    expires timestamptz NOT NULL, consumed timestamptz, revoked boolean NOT NULL DEFAULT false,
    UNIQUE (draft_id, draft_hash)
);
CREATE TABLE tickets (
    id text PRIMARY KEY, equipment_id text NOT NULL REFERENCES equipment,
    title text NOT NULL, description text NOT NULL, status text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    approval_id uuid UNIQUE REFERENCES approvals, idempotency_key uuid UNIQUE
);
CREATE TABLE mcp_contexts (
    digest text PRIMARY KEY, request_id uuid NOT NULL REFERENCES requests,
    user_id text NOT NULL REFERENCES app_users, client_id text NOT NULL,
    tool text NOT NULL, expires timestamptz NOT NULL, used_at timestamptz
);
CREATE TABLE mcp_tokens (
    digest text PRIMARY KEY, client_id text NOT NULL, scope text NOT NULL,
    resource text NOT NULL, expires timestamptz NOT NULL
);
CREATE TABLE document_versions (
    id uuid PRIMARY KEY, document_id uuid NOT NULL, version integer NOT NULL,
    digest text NOT NULL, title text NOT NULL, license text NOT NULL,
    family text NOT NULL, model text, object_key text NOT NULL,
    status text NOT NULL, extraction_version text,
    text_revision text, image_revision text,
    UNIQUE (document_id, version)
);
CREATE TABLE document_acl (
    version_id uuid REFERENCES document_versions, group_id text REFERENCES app_groups,
    PRIMARY KEY (version_id, group_id)
);
CREATE TABLE elements (
    id uuid PRIMARY KEY, version_id uuid NOT NULL REFERENCES document_versions,
    page integer NOT NULL, page_label text NOT NULL, bbox jsonb NOT NULL,
    kind text NOT NULL, body text NOT NULL, object_key text, digest text NOT NULL
);
CREATE TABLE audit_events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    timestamp timestamptz NOT NULL DEFAULT now(), user_id text, request_id uuid,
    event text NOT NULL, result text NOT NULL
);
CREATE INDEX elements_version ON elements(version_id);
CREATE INDEX interventions_equipment_date ON interventions(equipment_id, date DESC);
CREATE INDEX tickets_equipment_date ON tickets(equipment_id, created_at DESC);
"""


def upgrade() -> None:
    for statement in SCHEMA.strip().split(";"):
        if statement.strip():
            op.execute(statement)


def downgrade() -> None:
    op.execute(
        "DROP TABLE audit_events, elements, document_acl, document_versions, mcp_tokens, "
        "mcp_contexts, tickets, approvals, drafts, requests, interventions, equipment_acl, "
        "equipment, sessions, memberships, app_users, app_groups"
    )
