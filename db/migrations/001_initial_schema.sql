-- Vellore Nexus — Normalized Relational Schema (SQLite 3 WAL + FTS5)
-- Production PostgreSQL 16 equivalent: db/migrations/001_initial_schema_pg.sql
-- Provisional institutional concept for VIT Vellore (not officially endorsed).

PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;
PRAGMA busy_timeout = 5000;

-- ============================================================================
-- 1. INSTITUTIONAL TAXONOMY (Verified VIT Vellore 17 Schools & 13 Centres)
-- ============================================================================
CREATE TABLE IF NOT EXISTS academic_schools (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,           -- e.g., SCOPE, SENSE, SMEC, SCHEME, SBST, VIT BS
    name TEXT NOT NULL,
    campus TEXT NOT NULL DEFAULT 'VIT Vellore',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS departments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    school_id INTEGER NOT NULL REFERENCES academic_schools(id) ON DELETE RESTRICT,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS degree_programmes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    school_id INTEGER NOT NULL REFERENCES academic_schools(id) ON DELETE RESTRICT,
    code TEXT NOT NULL UNIQUE,           -- 3-letter VIT code e.g., BCE, BME, BCL, BEE, MIS, PHD
    name TEXT NOT NULL,
    level TEXT NOT NULL CHECK (level IN ('UG', 'PG', 'INTEGRATED', 'PHD')),
    duration_years INTEGER NOT NULL DEFAULT 4
);

CREATE TABLE IF NOT EXISTS research_centres (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE,           -- e.g., C-FAIR, V-SPACE, ARC, CNBT, VIT-TBI
    name TEXT NOT NULL,
    focus_area TEXT NOT NULL,
    website_url TEXT
);

-- ============================================================================
-- 2. USERS, AUTHENTICATION, IDENTITY VERIFICATION & DPDP COMPLIANCE
-- ============================================================================
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,         -- scrypt$salt$hash
    full_name TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN (
        'UG_STUDENT', 'PG_STUDENT', 'PHD_SCHOLAR', 'FACULTY',
        'DEPT_ADMIN', 'UNIV_ADMIN', 'MODERATOR', 'ALUMNI'
    )),
    status TEXT NOT NULL DEFAULT 'PENDING_VERIFICATION' CHECK (status IN (
        'PENDING_VERIFICATION', 'ACTIVE', 'SUSPENDED', 'DEACTIVATED', 'ALUMNI_ARCHIVED'
    )),
    email_verified INTEGER NOT NULL DEFAULT 0,
    email_verify_token TEXT,
    email_verified_at TEXT,
    last_reverified_at TEXT,             -- 6-month re-verification tracking (ResearchGate pattern)
    is_minor INTEGER NOT NULL DEFAULT 0, -- DPDP Act Section 9 (<18 years old)
    parental_consent_status TEXT NOT NULL DEFAULT 'NOT_REQUIRED' CHECK (parental_consent_status IN (
        'NOT_REQUIRED', 'PENDING', 'VERIFIED_INSTITUTIONAL', 'VERIFIED_DIGILOCKER_TOKEN', 'DENIED'
    )),
    parent_guardian_email TEXT,
    failed_login_attempts INTEGER NOT NULL DEFAULT 0,
    locked_until TEXT,
    suspension_reason TEXT,
    is_synthetic_seed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS institutional_identities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    registration_number TEXT UNIQUE,     -- VIT Vellore YYXXX0NNN (students/PhD) or Employee ID (faculty)
    school_id INTEGER REFERENCES academic_schools(id),
    department_id INTEGER REFERENCES departments(id),
    programme_id INTEGER REFERENCES degree_programmes(id),
    admission_year INTEGER,
    graduation_year INTEGER,
    academic_year INTEGER,               -- 1..5
    verification_level TEXT NOT NULL DEFAULT 'EMAIL_ONLY' CHECK (verification_level IN (
        'EMAIL_ONLY', 'PENDING_ADMIN_REVIEW', 'ADMIN_VERIFIED', 'SSO_VERIFIED', 'REJECTED'
    )),
    verification_notes TEXT,
    verified_by INTEGER REFERENCES users(id),
    verified_at TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,                 -- opaque 256-bit random hex token
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    csrf_token TEXT NOT NULL,
    ip_address TEXT,
    user_agent TEXT,
    expires_at TEXT NOT NULL,
    revoked_at TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS password_resets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,
    expires_at TEXT NOT NULL,
    used_at TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS dpdp_consents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    notice_version TEXT NOT NULL DEFAULT 'v1.0-DPDP-2025',
    purpose TEXT NOT NULL,               -- e.g., 'ACADEMIC_COLLABORATION', 'EMAIL_DIGEST', 'PARENTAL_CONSENT'
    granted INTEGER NOT NULL DEFAULT 1,
    granted_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    withdrawn_at TEXT
);

-- ============================================================================
-- 3. PROFILES, SKILLS & PRIVACY SETTINGS
-- ============================================================================
CREATE TABLE IF NOT EXISTS student_profiles (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    headline TEXT DEFAULT '',
    bio TEXT DEFAULT '',
    specialization TEXT DEFAULT '',
    avatar_url TEXT DEFAULT '',
    research_interests TEXT DEFAULT '[]',       -- JSON array of strings
    domain_expertise TEXT DEFAULT '[]',         -- JSON array
    programming_languages TEXT DEFAULT '[]',    -- JSON array
    tools_technologies TEXT DEFAULT '[]',       -- JSON array
    non_technical_skills TEXT DEFAULT '[]',     -- JSON array
    previous_projects TEXT DEFAULT '[]',        -- JSON array of {title, role, summary, url}
    publications TEXT DEFAULT '[]',             -- JSON array of {title, venue, year, url}
    hackathon_achievements TEXT DEFAULT '[]',   -- JSON array
    certifications TEXT DEFAULT '[]',           -- JSON array
    portfolio_url TEXT DEFAULT '',
    github_url TEXT DEFAULT '',
    linkedin_url TEXT DEFAULT '',
    open_to_collaboration INTEGER NOT NULL DEFAULT 1,
    availability_hours_week INTEGER NOT NULL DEFAULT 8,
    preferred_categories TEXT DEFAULT '[]',     -- JSON array
    preferred_commitment TEXT NOT NULL DEFAULT 'MEDIUM' CHECK (preferred_commitment IN ('LOW', 'MEDIUM', 'HIGH', 'FLEXIBLE')),
    -- Privacy Controls (private identifiers NEVER exposed by default)
    show_email INTEGER NOT NULL DEFAULT 0,
    show_reg_no INTEGER NOT NULL DEFAULT 0,
    show_in_directory INTEGER NOT NULL DEFAULT 1,
    allow_direct_messages TEXT NOT NULL DEFAULT 'REQUESTS_ONLY' CHECK (allow_direct_messages IN ('EVERYONE_VERIFIED', 'REQUESTS_ONLY', 'TEAM_ONLY')),
    show_showcase_credits INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS faculty_profiles (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    designation TEXT NOT NULL DEFAULT 'Assistant Professor',
    cabin_location TEXT DEFAULT '',
    research_centre_id INTEGER REFERENCES research_centres(id),
    research_areas TEXT DEFAULT '[]',           -- JSON array
    lab_facilities TEXT DEFAULT '[]',           -- JSON array
    google_scholar_url TEXT DEFAULT '',
    orcid_id TEXT DEFAULT '',
    accepting_mentees INTEGER NOT NULL DEFAULT 1,
    accepting_ra INTEGER NOT NULL DEFAULT 1,
    bio TEXT DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS skills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL CHECK (category IN ('TECHNICAL', 'DOMAIN', 'RESEARCH', 'NON_TECHNICAL', 'TOOL'))
);

CREATE TABLE IF NOT EXISTS user_skills (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    skill_id INTEGER NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    proficiency TEXT NOT NULL DEFAULT 'INTERMEDIATE' CHECK (proficiency IN ('BEGINNER', 'INTERMEDIATE', 'ADVANCED')),
    PRIMARY KEY (user_id, skill_id)
);

-- ============================================================================
-- 4. PROJECT MARKETPLACE, MULTI-ROLE RECRUITMENT & APPLICATIONS
-- ============================================================================
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    short_summary TEXT NOT NULL,
    detailed_description TEXT NOT NULL,
    problem_statement TEXT NOT NULL DEFAULT '',
    proposed_solution TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL CHECK (category IN (
        'ACADEMIC_PROJECT', 'MULTIDISCIPLINARY_PROJECT', 'INNOVATIVE_DESIGN_PROJECT',
        'CAPSTONE_PROJECT', 'TARP', 'PERSONAL_PROJECT', 'RESEARCH_PAPER',
        'RESEARCH_ASSISTANTSHIP', 'HACKATHON', 'TECHNICAL_COMPETITION',
        'STARTUP_IDEA', 'OPEN_SOURCE', 'ROBOTICS', 'PRODUCT_DEVELOPMENT',
        'SOCIAL_IMPACT', 'INTERDISCIPLINARY_INNOVATION', 'FACULTY_LED_RESEARCH', 'OTHER'
    )),
    domains TEXT NOT NULL DEFAULT '[]',         -- JSON array
    objectives TEXT NOT NULL DEFAULT '[]',      -- JSON array
    expected_deliverables TEXT NOT NULL DEFAULT '[]',
    stage TEXT NOT NULL DEFAULT 'IDEATION' CHECK (stage IN ('IDEATION', 'PROTOTYPING', 'MVP', 'RESEARCH_ACTIVE', 'TESTING', 'COMPLETED')),
    total_team_size INTEGER NOT NULL DEFAULT 4 CHECK (total_team_size >= 1 AND total_team_size <= 50),
    beginner_friendly INTEGER NOT NULL DEFAULT 0,
    weekly_commitment_hours INTEGER NOT NULL DEFAULT 8,
    duration_weeks INTEGER NOT NULL DEFAULT 12,
    application_deadline TEXT,                  -- ISO YYYY-MM-DD
    competition_deadline TEXT,
    work_mode TEXT NOT NULL DEFAULT 'HYBRID' CHECK (work_mode IN ('IN_PERSON', 'HYBRID', 'REMOTE')),
    project_location TEXT DEFAULT 'VIT Vellore Campus',
    lab_equipment_required TEXT DEFAULT '',
    mentor_id INTEGER REFERENCES users(id),
    mentor_name_external TEXT DEFAULT '',
    endorsement_status TEXT NOT NULL DEFAULT 'INDEPENDENT_STUDENT' CHECK (endorsement_status IN (
        'INDEPENDENT_STUDENT', 'FACULTY_SUPERVISED', 'INSTITUTION_FUNDED', 'VIT_TBI_INCUBATED'
    )),
    visibility TEXT NOT NULL DEFAULT 'VERIFIED_UNIVERSITY' CHECK (visibility IN (
        'VERIFIED_UNIVERSITY', 'LIMITED_SUMMARY', 'APPLICATION_ONLY', 'ACCEPTED_TEAM_ONLY', 'INVITATION_ONLY'
    )),
    ip_expectations TEXT NOT NULL DEFAULT 'Joint team attribution; timestamps do not constitute legal IP ownership.',
    compensation_status TEXT NOT NULL DEFAULT 'UNPAID' CHECK (compensation_status IN ('UNPAID', 'STIPEND', 'GRANT_FUNDED', 'ACADEMIC_CREDIT', 'EQUITY_DISCUSSION')),
    supporting_links TEXT NOT NULL DEFAULT '[]', -- JSON array
    github_repo_url TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'OPEN' CHECK (status IN ('DRAFT', 'OPEN', 'CLOSED', 'ARCHIVED', 'COMPLETED', 'REMOVED_MODERATION')),
    school_id INTEGER REFERENCES academic_schools(id),
    research_centre_id INTEGER REFERENCES research_centres(id),
    is_synthetic_seed INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS project_roles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    vacancies_total INTEGER NOT NULL CHECK (vacancies_total >= 1 AND vacancies_total <= 20),
    vacancies_filled INTEGER NOT NULL DEFAULT 0 CHECK (vacancies_filled >= 0 AND vacancies_filled <= vacancies_total),
    required_skills TEXT NOT NULL DEFAULT '[]',      -- JSON array of skill names
    preferred_schools TEXT NOT NULL DEFAULT '[]',    -- JSON array of school codes
    experience_level TEXT NOT NULL DEFAULT 'ANY' CHECK (experience_level IN ('ANY', 'BEGINNER', 'INTERMEDIATE', 'ADVANCED')),
    is_open INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS screening_questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    role_id INTEGER NOT NULL REFERENCES project_roles(id) ON DELETE CASCADE,
    question_text TEXT NOT NULL,
    is_required INTEGER NOT NULL DEFAULT 1,
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    role_id INTEGER NOT NULL REFERENCES project_roles(id) ON DELETE CASCADE,
    applicant_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    statement_of_interest TEXT NOT NULL,
    relevant_experience TEXT NOT NULL DEFAULT '',
    availability_hours INTEGER NOT NULL DEFAULT 8,
    attachment_filename TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'SUBMITTED' CHECK (status IN (
        'SUBMITTED', 'UNDER_REVIEW', 'SHORTLISTED', 'DISCUSSION_REQUESTED',
        'ACCEPTED', 'REJECTED', 'WAITLISTED', 'WITHDRAWN'
    )),
    owner_notes TEXT DEFAULT '',
    decided_by INTEGER REFERENCES users(id),
    decided_at TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    UNIQUE (role_id, applicant_id)
);

CREATE TABLE IF NOT EXISTS application_answers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    question_id INTEGER NOT NULL REFERENCES screening_questions(id) ON DELETE CASCADE,
    answer_text TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS team_memberships (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role_id INTEGER REFERENCES project_roles(id) ON DELETE SET NULL,
    team_role TEXT NOT NULL DEFAULT 'MEMBER' CHECK (team_role IN ('OWNER', 'CO_LEAD', 'MENTOR', 'MEMBER')),
    status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE', 'DEPARTED', 'REMOVED')),
    joined_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    departed_at TEXT,
    UNIQUE (project_id, user_id)
);

CREATE TABLE IF NOT EXISTS invitations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    role_id INTEGER REFERENCES project_roles(id) ON DELETE SET NULL,
    inviter_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    invitee_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    message TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'ACCEPTED', 'DECLINED', 'EXPIRED')),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    responded_at TEXT
);

CREATE TABLE IF NOT EXISTS saved_projects (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    PRIMARY KEY (user_id, project_id)
);

CREATE TABLE IF NOT EXISTS saved_searches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    filter_json TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

-- ============================================================================
-- 5. TEAM COLLABORATION WORKSPACE
-- ============================================================================
CREATE TABLE IF NOT EXISTS workspace_announcements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    author_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS workspace_discussions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    author_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS workspace_milestones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    due_date TEXT,
    status TEXT NOT NULL DEFAULT 'PLANNED' CHECK (status IN ('PLANNED', 'IN_PROGRESS', 'COMPLETED')),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS workspace_tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    milestone_id INTEGER REFERENCES workspace_milestones(id) ON DELETE SET NULL,
    assignee_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'TODO' CHECK (status IN ('TODO', 'IN_PROGRESS', 'REVIEW', 'DONE')),
    due_date TEXT,
    created_by INTEGER NOT NULL REFERENCES users(id),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS workspace_resources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    added_by INTEGER NOT NULL REFERENCES users(id),
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    resource_type TEXT NOT NULL DEFAULT 'LINK' CHECK (resource_type IN ('GITHUB', 'DOC', 'DATASET', 'MEETING', 'LINK')),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS workspace_contributions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    summary TEXT NOT NULL,
    hours_logged REAL DEFAULT 0,
    logged_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

-- ============================================================================
-- 6. MESSAGING, BLOCKING & NOTIFICATIONS
-- ============================================================================
CREATE TABLE IF NOT EXISTS conversations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    context_type TEXT NOT NULL DEFAULT 'DIRECT' CHECK (context_type IN ('DIRECT', 'APPLICATION', 'TEAM')),
    project_id INTEGER REFERENCES projects(id) ON DELETE SET NULL,
    is_request_accepted INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS conversation_participants (
    conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    PRIMARY KEY (conversation_id, user_id)
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    sender_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    body TEXT NOT NULL,
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS user_blocks (
    blocker_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    blocked_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    PRIMARY KEY (blocker_id, blocked_id)
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category TEXT NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    link_url TEXT DEFAULT '',
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS notification_preferences (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    application_updates INTEGER NOT NULL DEFAULT 1,
    team_invitations INTEGER NOT NULL DEFAULT 1,
    project_recommendations INTEGER NOT NULL DEFAULT 1,
    deadline_reminders INTEGER NOT NULL DEFAULT 1,
    faculty_announcements INTEGER NOT NULL DEFAULT 1,
    email_digest_frequency TEXT NOT NULL DEFAULT 'WEEKLY' CHECK (email_digest_frequency IN ('OFF', 'DAILY', 'WEEKLY'))
);

-- ============================================================================
-- 7. SHOWCASE, MODERATION, GOVERNANCE & AUDIT LOGS (DPDP 1-Year Retention)
-- ============================================================================
CREATE TABLE IF NOT EXISTS project_showcases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL UNIQUE REFERENCES projects(id) ON DELETE CASCADE,
    outcome_summary TEXT NOT NULL,
    deliverables_summary TEXT NOT NULL DEFAULT '',
    technologies_used TEXT NOT NULL DEFAULT '[]',
    demo_video_url TEXT DEFAULT '',
    github_url TEXT DEFAULT '',
    publication_url TEXT DEFAULT '',
    competition_awards TEXT DEFAULT '',
    faculty_verified INTEGER NOT NULL DEFAULT 0,
    verified_by_faculty_id INTEGER REFERENCES users(id),
    published_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reporter_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    target_type TEXT NOT NULL CHECK (target_type IN ('PROJECT', 'USER', 'MESSAGE', 'SHOWCASE')),
    target_id INTEGER NOT NULL,
    reason TEXT NOT NULL CHECK (reason IN (
        'SPAM', 'FAKE_LISTING', 'HARASSMENT', 'IMPERSONATION', 'PLAGIARISM',
        'FRAUDULENT_RECRUITMENT', 'COMMERCIAL_SOLICITATION', 'INAPPROPRIATE_CONTENT', 'PRIVACY_MISUSE'
    )),
    details TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN', 'UNDER_REVIEW', 'RESOLVED_ACTIONED', 'DISMISSED', 'APPEALED')),
    appeal_text TEXT DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    resolved_at TEXT
);

CREATE TABLE IF NOT EXISTS moderation_actions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_id INTEGER REFERENCES reports(id) ON DELETE SET NULL,
    moderator_id INTEGER NOT NULL REFERENCES users(id),
    action_type TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_id INTEGER NOT NULL,
    rationale TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT DEFAULT '',
    ip_address TEXT DEFAULT '',
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS platform_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_by INTEGER REFERENCES users(id),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

-- ============================================================================
-- 8. INDEXES & FULL-TEXT SEARCH (FTS5)
-- ============================================================================
CREATE INDEX IF NOT EXISTS idx_users_role_status ON users(role, status);
CREATE INDEX IF NOT EXISTS idx_identity_school ON institutional_identities(school_id, verification_level);
CREATE INDEX IF NOT EXISTS idx_projects_status_deadline ON projects(status, application_deadline);
CREATE INDEX IF NOT EXISTS idx_projects_category_school ON projects(category, school_id);
CREATE INDEX IF NOT EXISTS idx_roles_project_open ON project_roles(project_id, is_open);
CREATE INDEX IF NOT EXISTS idx_applications_project_status ON applications(project_id, status);
CREATE INDEX IF NOT EXISTS idx_applications_applicant ON applications(applicant_id, status);
CREATE INDEX IF NOT EXISTS idx_memberships_user ON team_memberships(user_id, status);
CREATE INDEX IF NOT EXISTS idx_notifications_user_read ON notifications(user_id, is_read);
CREATE INDEX IF NOT EXISTS idx_audit_logs_created ON audit_logs(created_at);
CREATE INDEX IF NOT EXISTS idx_reports_status ON reports(status, created_at);

CREATE VIRTUAL TABLE IF NOT EXISTS projects_fts USING fts5(
    title, short_summary, detailed_description, domains,
    content='projects', content_rowid='id'
);

CREATE TRIGGER IF NOT EXISTS projects_ai AFTER INSERT ON projects BEGIN
    INSERT INTO projects_fts(rowid, title, short_summary, detailed_description, domains)
    VALUES (new.id, new.title, new.short_summary, new.detailed_description, new.domains);
END;

CREATE TRIGGER IF NOT EXISTS projects_ad AFTER DELETE ON projects BEGIN
    INSERT INTO projects_fts(projects_fts, rowid, title, short_summary, detailed_description, domains)
    VALUES('delete', old.id, old.title, old.short_summary, old.detailed_description, old.domains);
END;

CREATE TRIGGER IF NOT EXISTS projects_au AFTER UPDATE ON projects BEGIN
    INSERT INTO projects_fts(projects_fts, rowid, title, short_summary, detailed_description, domains)
    VALUES('delete', old.id, old.title, old.short_summary, old.detailed_description, old.domains);
    INSERT INTO projects_fts(rowid, title, short_summary, detailed_description, domains)
    VALUES (new.id, new.title, new.short_summary, new.detailed_description, new.domains);
END;
