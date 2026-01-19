"""Main API Gateway - Orchestrates the entire system."""
from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional
import structlog
import uuid

from backend.shared.models import (
    CustomerMessage,
    ActionRecommendation,
    ApprovalRequest,
    ExecutedAction,
    UserRole,
    ApprovalStatus
)
from backend.shared.config import settings
from backend.ai_orchestration.intent_classifier import IntentClassifier
from backend.ai_orchestration.recommendation_engine import RecommendationEngine
from backend.sap_integration.sap_client import SAPClient
from backend.salesforce_integration.salesforce_client import SalesforceClient
from backend.approval_workflow.approval_service import ApprovalService
from backend.audit_logging.audit_service import AuditService
from backend.shared.exceptions import (
    ControlledAIException,
    SAPUnavailableException,
    LowConfidenceException,
    AmbiguousIntentException,
    HostileInputException,
    ApprovalRequiredException
)

logger = structlog.get_logger()

app = FastAPI(
    title="Controlled AI Orchestration System",
    description="Enterprise AI system with human-in-the-loop approval",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # Frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize services
intent_classifier = IntentClassifier()
recommendation_engine = RecommendationEngine()
sap_client = SAPClient()
salesforce_client = SalesforceClient()
approval_service = ApprovalService()
audit_service = AuditService()


def get_current_user_role(authorization: Optional[str] = Header(None)) -> UserRole:
    """Extract user role from authorization header."""
    # In production, validate JWT token
    # For now, simple header-based auth
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization required")
    
    # Parse "Bearer <token>" or "Role <role>"
    parts = authorization.split()
    if len(parts) == 2 and parts[0].lower() == "role":
        try:
            return UserRole(parts[1].lower())
        except ValueError:
            pass
    
    # Default to agent for demo
    return UserRole.AGENT


@app.get("/")
async def root():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "system": "Controlled AI Orchestration System",
        "version": "1.0.0"
    }


@app.post("/api/v1/process-message", response_model=dict)
async def process_customer_message(
    message: CustomerMessage,
    user_role: UserRole = Depends(get_current_user_role)
):
    """
    Main orchestration endpoint.
    
    Processes customer message through:
    1. Intent classification
    2. SAP data retrieval (read-only)
    3. Recommendation generation
    4. Approval request creation
    5. Audit logging
    """
    logger.info("processing_message", message_id=message.message_id)
    
    try:
        # Step 1: Classify intent
        intent = intent_classifier.classify_intent(message)
        
        # Step 2: Retrieve SAP data (if needed)
        sap_data = None
        if intent.entities.get("order_id"):
            try:
                sap_data = sap_client.get_order_status(intent.entities["order_id"])
            except SAPUnavailableException as e:
                logger.warning("sap_unavailable_using_cache", error=str(e))
                # Continue with cached/stale data if available
        
        # Step 3: Generate recommendation
        recommendation = recommendation_engine.generate_recommendation(intent, sap_data)
        
        # Log recommendation
        audit_service.log_recommendation(recommendation)
        
        # Step 4: Create approval request
        approval = approval_service.create_approval_request(recommendation)
        audit_service.log_approval_request(approval)
        
        # Step 5: Handle escalation if needed
        if approval.status == ApprovalStatus.ESCALATED:
            audit_service.log_escalation(
                escalation_reason="low_confidence",
                recommendation_id=recommendation.recommendation_id,
                message_id=message.message_id,
                details={"confidence": recommendation.confidence}
            )
        
        return {
            "message_id": message.message_id,
            "intent": intent.intent,
            "confidence": intent.confidence,
            "recommendation_id": recommendation.recommendation_id,
            "approval_id": approval.approval_id,
            "status": approval.status.value,
            "action_type": recommendation.action_type.value,
            "requires_approval": True,
            "escalated": approval.status == ApprovalStatus.ESCALATED
        }
        
    except HostileInputException:
        audit_service.log_escalation(
            escalation_reason="hostile_input",
            message_id=message.message_id
        )
        raise HTTPException(
            status_code=400,
            detail="Hostile input detected. Escalated to human review."
        )
    except AmbiguousIntentException as e:
        audit_service.log_escalation(
            escalation_reason="ambiguous_intent",
            message_id=message.message_id
        )
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )
    except LowConfidenceException as e:
        audit_service.log_escalation(
            escalation_reason="low_confidence",
            message_id=message.message_id
        )
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )
    except ControlledAIException as e:
        logger.error("controlled_ai_error", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/approvals/pending", response_model=list)
async def list_pending_approvals(
    limit: int = 100,
    user_role: UserRole = Depends(get_current_user_role)
):
    """List pending approval requests."""
    approvals = approval_service.list_pending_approvals(limit=limit)
    return [approval.dict() for approval in approvals]


@app.get("/api/v1/approvals/escalated", response_model=list)
async def list_escalated_approvals(
    limit: int = 100,
    user_role: UserRole = Depends(get_current_user_role)
):
    """List escalated approval requests."""
    approvals = approval_service.list_escalated_approvals(limit=limit)
    return [approval.dict() for approval in approvals]


@app.get("/api/v1/approvals/{approval_id}", response_model=dict)
async def get_approval(
    approval_id: str,
    user_role: UserRole = Depends(get_current_user_role)
):
    """Get approval request details."""
    approval = approval_service.get_approval_request(approval_id)
    if not approval:
        raise HTTPException(status_code=404, detail="Approval not found")
    return approval.dict()


@app.post("/api/v1/approvals/{approval_id}/approve", response_model=dict)
async def approve_action(
    approval_id: str,
    user_role: UserRole = Depends(get_current_user_role)
):
    """
    Approve an action.
    
    Requires Manager or Admin role.
    """
    try:
        approval = approval_service.approve_action(
            approval_id=approval_id,
            approver_id="user_123",  # In production, extract from auth token
            approver_role=user_role
        )
        
        audit_service.log_approval(approval, approver_id="user_123")
        
        return {
            "approval_id": approval.approval_id,
            "status": approval.status.value,
            "approved_at": approval.approved_at.isoformat() if approval.approved_at else None
        }
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/approvals/{approval_id}/reject", response_model=dict)
async def reject_action(
    approval_id: str,
    rejection_reason: str,
    user_role: UserRole = Depends(get_current_user_role)
):
    """Reject an action."""
    try:
        approval = approval_service.reject_action(
            approval_id=approval_id,
            approver_id="user_123",
            rejection_reason=rejection_reason
        )
        
        audit_service.log_rejection(approval, approver_id="user_123", rejection_reason=rejection_reason)
        
        return {
            "approval_id": approval.approval_id,
            "status": approval.status.value
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/v1/approvals/{approval_id}/execute", response_model=dict)
async def execute_approved_action(
    approval_id: str,
    user_role: UserRole = Depends(get_current_user_role)
):
    """
    Execute an approved action.
    
    CRITICAL: This endpoint validates approval before execution.
    No action can be executed without explicit approval.
    """
    try:
        # Validate approval
        approval = approval_service.validate_approval_for_execution(approval_id)
        
        # Execute action
        execution = salesforce_client.execute_action(
            action_type=approval.action_type,
            parameters=approval.parameters,
            approval_id=approval.approval_id,
            approver_id=approval.approver_id or "unknown"
        )
        
        # Log execution
        audit_service.log_execution(execution)
        
        return {
            "execution_id": execution.execution_id,
            "success": execution.success,
            "result": execution.result,
            "error": execution.error
        }
    except ApprovalRequiredException as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        logger.error("execution_failed", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/audit-logs", response_model=list)
async def query_audit_logs(
    event_type: Optional[str] = None,
    user_id: Optional[str] = None,
    recommendation_id: Optional[str] = None,
    approval_id: Optional[str] = None,
    limit: int = 100,
    user_role: UserRole = Depends(get_current_user_role)
):
    """Query audit logs."""
    # Only admins can query audit logs
    if user_role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin role required")
    
    logs = audit_service.query_logs(
        event_type=event_type,
        user_id=user_id,
        recommendation_id=recommendation_id,
        approval_id=approval_id,
        limit=limit
    )
    
    return [log.dict() for log in logs]


@app.get("/api/v1/audit-logs/{log_id}/verify", response_model=dict)
async def verify_audit_log(
    log_id: str,
    user_role: UserRole = Depends(get_current_user_role)
):
    """Verify audit log integrity."""
    if user_role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin role required")
    
    is_valid = audit_service.verify_log_integrity(log_id)
    return {
        "log_id": log_id,
        "integrity_verified": is_valid
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=settings.DEBUG
    )
