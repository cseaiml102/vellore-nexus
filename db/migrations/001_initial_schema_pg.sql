-- Vellore Nexus — Production PostgreSQL 16 Schema (40,000+ Users Scale)
-- Parity DDL for University-Managed On-Premises or Cloud PostgreSQL 16 Deployment.
-- Uses JSONB, TSVECTOR + GIN full-text indexing, CHECK constraints, and row-level
-- SELECT ... FOR UPDATE locking on project_roles for concurrency-safe vacancy enforcement.

CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE academic_schools (
    id SERIAL PRIMARY KEY,
    code VARCHAR(16) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL,
    campus VARCHAR(64) NOT NULL DEFAULT 'VIT Vellore',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE departments (
    id SERIAL PRIMARY KEY,
    school_id INTEGER NOT NULL REFERENCES academic_schools(id) ON DELETE RESTRICT,
    code VARCHAR(24) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE degree_programmes (
    id SERIAL PRIMARY KEY,
    school_id INTEGER NOT NULL REFERENCES academic_schools(id) ON DELETE RESTRICT,
    code VARCHAR(16) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL,
    level VARCHAR(16) NOT NULL CHECK (level IN ('UG', 'PG', 'INTEGRATED', 'PHD')),
    duration_years SMALLINT NOT NULL DEFAULT 4
);

CREATE TABLE research_centres (
    id SERIAL PRIMARY KEY,
    code VARCHAR(24) NOT NULL UNIQUE,
    name VARCHAR(240) NOT NULL,
    focus_area TEXT NOT NULL,
    website_url TEXT
);

CREATE TABLE users (
    id BIGSERIAL PRIMARY KEY,
    email VARCHAR(254) NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name VARCHAR(160) NOT NULL,
    role VARCHAR(24) NOT NULL CHECK (role IN (
        'UG_STUDENT', 'PG_STUDENT', 'PHD_SCHOLAR', 'FACULTY',
        'DEPT_ADMIN', 'UNIV_ADMIN', 'MODERATOR', 'ALUMNI'
    )),
    status VARCHAR(24) NOT NULL DEFAULT 'PENDING_VERIFICATION' CHECK (status IN (
        'PENDING_VERIFICATION', 'ACTIVE', 'SUSPENDED', 'DEACTIVATED', 'ALUMNI_ARCHIVED'
    )),
    email_verified BOOLEAN NOT NULL DEFAULT FALSE,
    email_verify_token VARCHAR(128),
    email_verified_at TIMESTAMPTZ,
    last_reverified_at TIMESTAMPTZ,
    is_minor BOOLEAN NOT NULL DEFAULT FALSE,
    parental_consent_status VARCHAR(32) NOT NULL DEFAULT 'NOT_REQUIRED' CHECK (parental_consent_status IN (
        'NOT_REQUIRED', 'PENDING', 'VERIFIED_INSTITUTIONAL', 'VERIFIED_DIGILOCKER_TOKEN', 'DENIED'
    )),
    parent_guardian_email VARCHAR(254),
    failed_login_attempts SMALLINT NOT NULL DEFAULT 0,
    locked_until TIMESTAMPTZ,
    suspension_reason TEXT,
    is_synthetic_seed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE institutional_identities (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    registration_number VARCHAR(20) UNIQUE,
    school_id INTEGER REFERENCES academic_schools(id),
    department_id INTEGER REFERENCES departments(id),
    programme_id INTEGER REFERENCES degree_programmes(id),
    admission_year SMALLINT,
    graduation_year SMALLINT,
    academic_year SMALLINT,
    verification_level VARCHAR(24) NOT NULL DEFAULT 'EMAIL_ONLY' CHECK (verification_level IN (
        'EMAIL_ONLY', 'PENDING_ADMIN_REVIEW', 'ADMIN_VERIFIED', 'SSO_VERIFIED', 'REJECTED'
    )),
    verification_notes TEXT,
    verified_by BIGINT REFERENCES users(id),
    verified_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE projects (
    id BIGSERIAL PRIMARY KEY,
    owner_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(200) NOT NULL,
    short_summary TEXT NOT NULL,
    detailed_description TEXT NOT NULL,
    problem_statement TEXT NOT NULL DEFAULT '',
    proposed_solution TEXT NOT NULL DEFAULT '',
    category VARCHAR(40) NOT NULL,
    domains JSONB NOT NULL DEFAULT '[]'::jsonb,
    objectives JSONB NOT NULL DEFAULT '[]'::jsonb,
    expected_deliverables JSONB NOT NULL DEFAULT '[]'::jsonb,
    stage VARCHAR(24) NOT NULL DEFAULT 'IDEATION',
    total_team_size SMALLINT NOT NULL DEFAULT 4 CHECK (total_team_size BETWEEN 1 AND 50),
    beginner_friendly BOOLEAN NOT NULL DEFAULT FALSE,
    weekly_commitment_hours SMALLINT NOT NULL DEFAULT 8,
    duration_weeks SMALLINT NOT NULL DEFAULT 12,
    application_deadline DATE,
    competition_deadline DATE,
    work_mode VARCHAR(16) NOT NULL DEFAULT 'HYBRID',
    project_location VARCHAR(160) DEFAULT 'VIT Vellore Campus',
    lab_equipment_required TEXT DEFAULT '',
    mentor_id BIGINT REFERENCES users(id),
    endorsement_status VARCHAR(32) NOT NULL DEFAULT 'INDEPENDENT_STUDENT',
    visibility VARCHAR(32) NOT NULL DEFAULT 'VERIFIED_UNIVERSITY',
    ip_expectations TEXT NOT NULL,
    compensation_status VARCHAR(24) NOT NULL DEFAULT 'UNPAID',
    supporting_links JSONB NOT NULL DEFAULT '[]'::jsonb,
    github_repo_url TEXT DEFAULT '',
    status VARCHAR(24) NOT NULL DEFAULT 'OPEN',
    school_id INTEGER REFERENCES academic_schools(id),
    research_centre_id INTEGER REFERENCES research_centres(id),
    search_vector TSVECTOR GENERATED ALWAYS AS (
        setweight(to_tsvector('english', coalesce(title, '')), 'A') ||
        setweight(to_tsvector('english', coalesce(short_summary, '')), 'B') ||
        setweight(to_tsvector('english', coalesce(detailed_description, '')), 'C')
    ) STORED,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE project_roles (
    id BIGSERIAL PRIMARY KEY,
    project_id BIGINT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title VARCHAR(160) NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    vacancies_total SMALLINT NOT NULL CHECK (vacancies_total BETWEEN 1 AND 20),
    vacancies_filled SMALLINT NOT NULL DEFAULT 0 CHECK (vacancies_filled >= 0 AND vacancies_filled <= vacancies_total),
    required_skills JSONB NOT NULL DEFAULT '[]'::jsonb,
    preferred_schools JSONB NOT NULL DEFAULT '[]'::jsonb,
    experience_level VARCHAR(16) NOT NULL DEFAULT 'ANY',
    is_open BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE applications (
    id BIGSERIAL PRIMARY KEY,
    project_id BIGINT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    role_id BIGINT NOT NULL REFERENCES project_roles(id) ON DELETE CASCADE,
    applicant_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    statement_of_interest TEXT NOT NULL,
    relevant_experience TEXT NOT NULL DEFAULT '',
    availability_hours SMALLINT NOT NULL DEFAULT 8,
    attachment_filename VARCHAR(255) DEFAULT '',
    status VARCHAR(24) NOT NULL DEFAULT 'SUBMITTED',
    owner_notes TEXT DEFAULT '',
    decided_by BIGINT REFERENCES users(id),
    decided_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (role_id, applicant_id)
);

-- Production Indexes for 40,000+ User Scale
CREATE INDEX idx_pg_projects_search ON projects USING GIN (search_vector);
CREATE INDEX idx_pg_projects_domains ON projects USING GIN (domains);
CREATE INDEX idx_pg_projects_status_deadline ON projects (status, application_deadline) WHERE status = 'OPEN';
CREATE INDEX idx_pg_roles_skills ON project_roles USING GIN (required_skills);
CREATE INDEX idx_pg_applications_role_status ON applications (role_id, status);
CREATE INDEX idx_pg_identities_school ON institutional_identities (school_id, verification_level);
