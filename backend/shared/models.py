"""Shared data models."""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


class ConfidenceLevel(str, Enum):
    """Confidence levels for AI recommendations."""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class UserRole(str, Enum):
    """User roles in the system."""
    AGENT = "agent"
    MANAGER = "manager"
    ADMIN = "admin"


class ActionType(str, Enum):
    """Types of actions that can be proposed."""
    CREATE_CASE = "create_case"
    CREATE_TASK = "create_task"
    ASSIGN_OWNERSHIP = "assign_ownership"
    TRIGGER_WORKFLOW = "trigger_workflow"


class ApprovalStatus(str, Enum):
    """Approval status for actions."""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    ESCALATED = "escalated"


class CustomerMessage(BaseModel):
    """Customer communication input."""
    message_id: str
    channel: str  # email, call, message
    content: str
    language: Optional[str] = None  # auto-detected if not provided
    customer_id: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class IntentClassification(BaseModel):
    """AI intent classification result."""
    intent: str
    confidence: float
    confidence_level: ConfidenceLevel
    entities: Dict[str, Any] = Field(default_factory=dict)
    reasoning: Optional[str] = None


class SAPDataRequest(BaseModel):
    """Request for SAP data."""
    request_type: str  # stock_check, order_status, delivery_status
    parameters: Dict[str, Any] = Field(default_factory=dict)


class SAPDataResponse(BaseModel):
    """SAP data response."""
    data: Dict[str, Any]
    is_stale: bool = False
    cached_at: Optional[datetime] = None
    error: Optional[str] = None


class ActionRecommendation(BaseModel):
    """AI-generated action recommendation."""
    recommendation_id: str
    action_type: ActionType
    target_system: str  # salesforce
    parameters: Dict[str, Any]
    confidence: float
    confidence_level: ConfidenceLevel
    reasoning: str
    sap_context: Optional[SAPDataResponse] = None
    requires_approval: bool = True  # Always true by design


class ApprovalRequest(BaseModel):
    """Human approval request."""
    approval_id: str
    recommendation_id: str
    action_type: ActionType
    parameters: Dict[str, Any]
    confidence: float
    confidence_level: ConfidenceLevel
    reasoning: str
    sap_context: Optional[Dict[str, Any]] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    status: ApprovalStatus = ApprovalStatus.PENDING
    approver_id: Optional[str] = None
    approved_at: Optional[datetime] = None
    rejection_reason: Optional[str] = None


class ExecutedAction(BaseModel):
    """Record of an executed action."""
    execution_id: str
    approval_id: str
    action_type: ActionType
    target_system: str
    parameters: Dict[str, Any]
    result: Dict[str, Any]
    executed_at: datetime = Field(default_factory=datetime.utcnow)
    executed_by: str  # User ID who approved
    success: bool
    error: Optional[str] = None


class AuditLogEntry(BaseModel):
    """Immutable audit log entry."""
    log_id: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    event_type: str
    user_id: Optional[str] = None
    recommendation_id: Optional[str] = None
    approval_id: Optional[str] = None
    execution_id: Optional[str] = None
    action_type: Optional[ActionType] = None
    details: Dict[str, Any] = Field(default_factory=dict)
    confidence_score: Optional[float] = None
    signature: Optional[str] = None  # Cryptographic signature


class FailureMode(str, Enum):
    """Defined failure modes."""
    SAP_UNAVAILABLE = "sap_unavailable"
    AMBIGUOUS_INTENT = "ambiguous_intent"
    HOSTILE_INPUT = "hostile_input"
    INCOMPLETE_DATA = "incomplete_data"
    CONFLICTING_DATA = "conflicting_data"
    LOW_CONFIDENCE = "low_confidence"


class EscalationEvent(BaseModel):
    """Escalation event for human review."""
    escalation_id: str
    reason: FailureMode
    recommendation_id: Optional[str] = None
    message_id: Optional[str] = None
    details: Dict[str, Any] = Field(default_factory=dict)
    escalated_at: datetime = Field(default_factory=datetime.utcnow)
    resolved: bool = False
    resolved_by: Optional[str] = None
    resolved_at: Optional[datetime] = None
