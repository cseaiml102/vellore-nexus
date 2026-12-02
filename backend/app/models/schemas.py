from typing import Any, List, Optional
from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=254)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=120)
    role: str = Field(default="UG_STUDENT")
    registration_number: Optional[str] = Field(default=None, max_length=20)
    school_code: Optional[str] = Field(default="SCOPE", max_length=16)
    programme_code: Optional[str] = Field(default=None, max_length=16)
    academic_year: Optional[int] = Field(default=2, ge=1, le=5)
    graduation_year: Optional[int] = Field(default=2028, ge=2020, le=2035)
    is_minor: bool = False
    parent_guardian_email: Optional[str] = Field(default=None, max_length=254)
    dpdp_consent_accepted: bool = True


class LoginRequest(BaseModel):
    email: str
    password: str


class PasswordResetRequest(BaseModel):
    email: str


class PasswordResetConfirm(BaseModel):
    token: str
    new_password: str = Field(..., min_length=8, max_length=128)


class ProfileUpdateRequest(BaseModel):
    headline: Optional[str] = Field(default=None, max_length=200)
    bio: Optional[str] = Field(default=None, max_length=2000)
    specialization: Optional[str] = Field(default=None, max_length=120)
    research_interests: Optional[List[str]] = None
    domain_expertise: Optional[List[str]] = None
    programming_languages: Optional[List[str]] = None
    tools_technologies: Optional[List[str]] = None
    non_technical_skills: Optional[List[str]] = None
    skills: Optional[List[str]] = None
    previous_projects: Optional[List[dict]] = None
    publications: Optional[List[dict]] = None
    hackathon_achievements: Optional[List[str]] = None
    certifications: Optional[List[str]] = None
    portfolio_url: Optional[str] = Field(default=None, max_length=300)
    github_url: Optional[str] = Field(default=None, max_length=300)
    linkedin_url: Optional[str] = Field(default=None, max_length=300)
    open_to_collaboration: Optional[bool] = None
    availability_hours_week: Optional[int] = Field(default=None, ge=1, le=40)
    preferred_categories: Optional[List[str]] = None
    preferred_commitment: Optional[str] = None
    show_email: Optional[bool] = None
    show_reg_no: Optional[bool] = None
    show_in_directory: Optional[bool] = None
    allow_direct_messages: Optional[str] = None
    show_showcase_credits: Optional[bool] = None


class RoleCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=160)
    description: str = Field(default="", max_length=2000)
    vacancies_total: int = Field(default=1, ge=1, le=20)
    required_skills: List[str] = Field(default_factory=list)
    preferred_schools: List[str] = Field(default_factory=list)
    experience_level: str = Field(default="ANY")
    screening_questions: List[str] = Field(default_factory=list)


class ProjectCreateRequest(BaseModel):
    title: str = Field(..., min_length=4, max_length=200)
    short_summary: str = Field(..., min_length=10, max_length=500)
    detailed_description: str = Field(..., min_length=10, max_length=5000)
    problem_statement: str = Field(default="", max_length=3000)
    proposed_solution: str = Field(default="", max_length=3000)
    category: str = Field(default="INTERDISCIPLINARY_INNOVATION")
    domains: List[str] = Field(default_factory=list)
    objectives: List[str] = Field(default_factory=list)
    expected_deliverables: List[str] = Field(default_factory=list)
    stage: str = Field(default="IDEATION")
    total_team_size: int = Field(default=4, ge=1, le=50)
    beginner_friendly: bool = False
    weekly_commitment_hours: int = Field(default=8, ge=1, le=40)
    duration_weeks: int = Field(default=12, ge=1, le=104)
    application_deadline: Optional[str] = None
    competition_deadline: Optional[str] = None
    work_mode: str = Field(default="HYBRID")
    project_location: str = Field(default="VIT Vellore Campus", max_length=160)
    lab_equipment_required: str = Field(default="", max_length=500)
    mentor_id: Optional[int] = None
    mentor_name_external: str = Field(default="", max_length=160)
    endorsement_status: str = Field(default="INDEPENDENT_STUDENT")
    visibility: str = Field(default="VERIFIED_UNIVERSITY")
    ip_expectations: str = Field(
        default="Joint academic attribution. Platform timestamps and visibility controls do not independently establish legal IP ownership.",
        max_length=1000,
    )
    compensation_status: str = Field(default="UNPAID")
    supporting_links: List[str] = Field(default_factory=list)
    github_repo_url: str = Field(default="", max_length=300)
    status: str = Field(default="OPEN")
    school_code: Optional[str] = None
    research_centre_code: Optional[str] = None
    roles: List[RoleCreate] = Field(default_factory=list)


class ProjectUpdateRequest(BaseModel):
    title: Optional[str] = None
    short_summary: Optional[str] = None
    detailed_description: Optional[str] = None
    stage: Optional[str] = None
    status: Optional[str] = None
    visibility: Optional[str] = None
    application_deadline: Optional[str] = None
    github_repo_url: Optional[str] = None


class ApplicationCreateRequest(BaseModel):
    role_id: int
    statement_of_interest: str = Field(..., min_length=15, max_length=3000)
    relevant_experience: str = Field(default="", max_length=2000)
    availability_hours: int = Field(default=8, ge=1, le=40)
    answers: List[dict] = Field(default_factory=list)  # [{question_id, answer_text}]


class ApplicationStatusUpdate(BaseModel):
    status: str
    owner_notes: Optional[str] = Field(default=None, max_length=1000)


class InvitationCreateRequest(BaseModel):
    project_id: int
    role_id: Optional[int] = None
    invitee_id: int
    message: str = Field(default="", max_length=1000)


class MessageSendRequest(BaseModel):
    recipient_id: Optional[int] = None
    conversation_id: Optional[int] = None
    project_id: Optional[int] = None
    body: str = Field(..., min_length=1, max_length=2000)


class ReportCreateRequest(BaseModel):
    target_type: str
    target_id: int
    reason: str
    details: str = Field(..., min_length=10, max_length=2000)


class ModerationResolveRequest(BaseModel):
    status: str
    action_type: str
    rationale: str = Field(..., min_length=5, max_length=1000)


class WorkspaceTaskCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    description: str = Field(default="", max_length=1000)
    assignee_id: Optional[int] = None
    milestone_id: Optional[int] = None
    due_date: Optional[str] = None


class WorkspaceMilestoneCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    due_date: Optional[str] = None


class WorkspaceResourceCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=160)
    url: str = Field(..., min_length=4, max_length=500)
    resource_type: str = Field(default="LINK")


class ShowcaseCreateRequest(BaseModel):
    project_id: int
    outcome_summary: str = Field(..., min_length=15, max_length=2000)
    deliverables_summary: str = Field(default="", max_length=1500)
    technologies_used: List[str] = Field(default_factory=list)
    demo_video_url: str = Field(default="", max_length=300)
    github_url: str = Field(default="", max_length=300)
    publication_url: str = Field(default="", max_length=300)
    competition_awards: str = Field(default="", max_length=500)


class SavedSearchRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    filters: dict[str, Any] = Field(default_factory=dict)
