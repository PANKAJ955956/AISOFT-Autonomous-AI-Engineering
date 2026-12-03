"""Domain enums shared across models, schemas, and orchestration."""

from enum import Enum


class UserRole(str, Enum):
    ADMIN = "admin"
    ENGINEER = "engineer"
    REVIEWER = "reviewer"
    VIEWER = "viewer"


class ProjectStatus(str, Enum):
    DRAFT = "draft"
    PLANNING = "planning"
    IN_PROGRESS = "in_progress"
    WAITING_APPROVAL = "waiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"


class WorkflowStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    WAITING_APPROVAL = "waiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class WorkflowStage(str, Enum):
    REQUIREMENTS_ANALYSIS = "requirements_analysis"
    CLARIFICATION_GATE = "clarification_gate"
    PRODUCT_SPECIFICATION = "product_specification"
    ARCHITECTURE_DESIGN = "architecture_design"
    TASK_PLANNING = "task_planning"
    SPECIALIST_EXECUTION = "specialist_execution"
    SANDBOX_TESTING = "sandbox_testing"
    DEBUG_AND_REPAIR = "debug_and_repair"
    SECURITY_AND_REVIEW = "security_and_review"
    QUALITY_GATE = "quality_gate"
    HUMAN_APPROVAL = "human_approval"
    GITHUB_PUBLISH = "github_publish"
    COMPLETED = "completed"
    FAILED = "failed"


class AgentRole(str, Enum):
    MANAGER = "manager"
    PRODUCT = "product"
    ARCHITECT = "architect"
    FRONTEND = "frontend"
    BACKEND = "backend"
    DATABASE = "database"
    QA = "qa"
    SECURITY = "security"
    DEVOPS = "devops"
    REVIEWER = "reviewer"


class AgentExecutionStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class TaskStatus(str, Enum):
    PENDING = "pending"
    READY = "ready"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    BLOCKED = "blocked"


class TaskPriority(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ArtifactType(str, Enum):
    DOCUMENT = "document"
    ARCHITECTURE = "architecture"
    BACKEND_CODE = "backend_code"
    FRONTEND_CODE = "frontend_code"
    DATABASE_MIGRATION = "database_migration"
    TEST_CODE = "test_code"
    DEVOPS_CONFIG = "devops_config"
    SECURITY_REPORT = "security_report"
    REVIEW_REPORT = "review_report"


class SeverityLevel(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class ApprovalType(str, Enum):
    REQUIREMENT_CLARIFICATION = "requirement_clarification"
    ARCHITECTURE_DECISION = "architecture_decision"
    DESTRUCTIVE_CHANGE = "destructive_change"
    GITHUB_PUBLISH = "github_publish"
    PR_MERGE = "pr_merge"
    PRODUCTION_DEPLOY = "production_deploy"
    ESCALATION_REVIEW = "escalation_review"


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CHANGES_REQUESTED = "changes_requested"
