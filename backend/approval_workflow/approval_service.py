"""Human Approval Workflow Service."""
import uuid
from datetime import datetime
from typing import Optional, List
import structlog
from sqlalchemy import create_engine, Column, String, DateTime, Float, JSON, Enum as SQLEnum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

from backend.shared.models import (
    ActionRecommendation,
    ApprovalRequest,
    ApprovalStatus,
    UserRole,
    ActionType,
    ConfidenceLevel
)
from backend.shared.config import settings
from backend.shared.exceptions import ApprovalRequiredException, LowConfidenceException

logger = structlog.get_logger()

Base = declarative_base()


class ApprovalRequestDB(Base):
    """Database model for approval requests."""
    __tablename__ = "approval_requests"
    
    approval_id = Column(String, primary_key=True)
    recommendation_id = Column(String, nullable=False)
    action_type = Column(SQLEnum(ActionType), nullable=False)
    parameters = Column(JSON, nullable=False)
    confidence = Column(Float, nullable=False)
    confidence_level = Column(SQLEnum(ConfidenceLevel), nullable=False)
    reasoning = Column(String)
    sap_context = Column(JSON)
    status = Column(SQLEnum(ApprovalStatus), default=ApprovalStatus.PENDING)
    created_at = Column(DateTime, default=datetime.utcnow)
    approver_id = Column(String)
    approved_at = Column(DateTime)
    rejection_reason = Column(String)


class ApprovalService:
    """
    Human Approval Workflow Service.
    
    CRITICAL: All write actions must pass through this service.
    No action can be executed without explicit human approval.
    """
    
    def __init__(self):
        self.engine = create_engine(settings.DATABASE_URL, echo=settings.DATABASE_ECHO)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)
    
    def create_approval_request(
        self,
        recommendation: ActionRecommendation,
        user_id: Optional[str] = None
    ) -> ApprovalRequest:
        """
        Create an approval request from a recommendation.
        
        Low confidence recommendations are automatically escalated.
        """
        logger.info(
            "creating_approval_request",
            recommendation_id=recommendation.recommendation_id
        )
        
        # Low confidence → automatic escalation
        if recommendation.confidence_level == ConfidenceLevel.LOW:
            logger.warning(
                "low_confidence_escalation",
                recommendation_id=recommendation.recommendation_id,
                confidence=recommendation.confidence
            )
            approval = ApprovalRequest(
                approval_id=str(uuid.uuid4()),
                recommendation_id=recommendation.recommendation_id,
                action_type=recommendation.action_type,
                parameters=recommendation.parameters,
                confidence=recommendation.confidence,
                confidence_level=recommendation.confidence_level,
                reasoning=recommendation.reasoning,
                sap_context=recommendation.sap_context.dict() if recommendation.sap_context else None,
                status=ApprovalStatus.ESCALATED
            )
        else:
            approval = ApprovalRequest(
                approval_id=str(uuid.uuid4()),
                recommendation_id=recommendation.recommendation_id,
                action_type=recommendation.action_type,
                parameters=recommendation.parameters,
                confidence=recommendation.confidence,
                confidence_level=recommendation.confidence_level,
                reasoning=recommendation.reasoning,
                sap_context=recommendation.sap_context.dict() if recommendation.sap_context else None,
                status=ApprovalStatus.PENDING
            )
        
        # Save to database
        self._save_approval_request(approval)
        
        return approval
    
    def approve_action(
        self,
        approval_id: str,
        approver_id: str,
        approver_role: UserRole
    ) -> ApprovalRequest:
        """
        Approve an action.
        
        Requires Manager or Admin role for execution.
        Agents can only review.
        """
        logger.info(
            "approving_action",
            approval_id=approval_id,
            approver_id=approver_id,
            role=approver_role.value
        )
        
        # Check permissions
        if approver_role == UserRole.AGENT:
            raise PermissionError("Agents cannot approve actions. Manager or Admin role required.")
        
        approval = self.get_approval_request(approval_id)
        if not approval:
            raise ValueError(f"Approval request {approval_id} not found")
        
        if approval.status != ApprovalStatus.PENDING:
            raise ValueError(f"Approval request {approval_id} is not pending")
        
        # Update approval
        approval.status = ApprovalStatus.APPROVED
        approval.approver_id = approver_id
        approval.approved_at = datetime.utcnow()
        
        self._update_approval_request(approval)
        
        logger.info("action_approved", approval_id=approval_id)
        
        return approval
    
    def reject_action(
        self,
        approval_id: str,
        approver_id: str,
        rejection_reason: str
    ) -> ApprovalRequest:
        """Reject an action."""
        logger.info("rejecting_action", approval_id=approval_id, approver_id=approver_id)
        
        approval = self.get_approval_request(approval_id)
        if not approval:
            raise ValueError(f"Approval request {approval_id} not found")
        
        approval.status = ApprovalStatus.REJECTED
        approval.approver_id = approver_id
        approval.rejection_reason = rejection_reason
        approval.approved_at = datetime.utcnow()
        
        self._update_approval_request(approval)
        
        return approval
    
    def get_approval_request(self, approval_id: str) -> Optional[ApprovalRequest]:
        """Get approval request by ID."""
        session = self.Session()
        try:
            db_record = session.query(ApprovalRequestDB).filter_by(approval_id=approval_id).first()
            if not db_record:
                return None
            
            return self._db_to_model(db_record)
        finally:
            session.close()
    
    def list_pending_approvals(self, limit: int = 100) -> List[ApprovalRequest]:
        """List pending approval requests."""
        session = self.Session()
        try:
            db_records = session.query(ApprovalRequestDB).filter_by(
                status=ApprovalStatus.PENDING
            ).order_by(ApprovalRequestDB.created_at.desc()).limit(limit).all()
            
            return [self._db_to_model(record) for record in db_records]
        finally:
            session.close()
    
    def list_escalated_approvals(self, limit: int = 100) -> List[ApprovalRequest]:
        """List escalated approval requests."""
        session = self.Session()
        try:
            db_records = session.query(ApprovalRequestDB).filter_by(
                status=ApprovalStatus.ESCALATED
            ).order_by(ApprovalRequestDB.created_at.desc()).limit(limit).all()
            
            return [self._db_to_model(record) for record in db_records]
        finally:
            session.close()
    
    def validate_approval_for_execution(self, approval_id: str) -> ApprovalRequest:
        """
        Validate that an approval is ready for execution.
        
        Raises exception if approval is not approved.
        """
        approval = self.get_approval_request(approval_id)
        if not approval:
            raise ValueError(f"Approval request {approval_id} not found")
        
        if approval.status != ApprovalStatus.APPROVED:
            raise ApprovalRequiredException(
                f"Approval {approval_id} is not approved. Status: {approval.status}"
            )
        
        if not approval.approver_id:
            raise ApprovalRequiredException(
                f"Approval {approval_id} has no approver ID"
            )
        
        return approval
    
    def _save_approval_request(self, approval: ApprovalRequest):
        """Save approval request to database."""
        session = self.Session()
        try:
            db_record = ApprovalRequestDB(
                approval_id=approval.approval_id,
                recommendation_id=approval.recommendation_id,
                action_type=approval.action_type,
                parameters=approval.parameters,
                confidence=approval.confidence,
                confidence_level=approval.confidence_level,
                reasoning=approval.reasoning,
                sap_context=approval.sap_context,
                status=approval.status,
                created_at=approval.created_at,
                approver_id=approval.approver_id,
                approved_at=approval.approved_at,
                rejection_reason=approval.rejection_reason
            )
            session.add(db_record)
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error("failed_to_save_approval", error=str(e))
            raise
        finally:
            session.close()
    
    def _update_approval_request(self, approval: ApprovalRequest):
        """Update approval request in database."""
        session = self.Session()
        try:
            db_record = session.query(ApprovalRequestDB).filter_by(
                approval_id=approval.approval_id
            ).first()
            
            if db_record:
                db_record.status = approval.status
                db_record.approver_id = approval.approver_id
                db_record.approved_at = approval.approved_at
                db_record.rejection_reason = approval.rejection_reason
                session.commit()
        except Exception as e:
            session.rollback()
            logger.error("failed_to_update_approval", error=str(e))
            raise
        finally:
            session.close()
    
    def _db_to_model(self, db_record: ApprovalRequestDB) -> ApprovalRequest:
        """Convert database record to model."""
        return ApprovalRequest(
            approval_id=db_record.approval_id,
            recommendation_id=db_record.recommendation_id,
            action_type=db_record.action_type,
            parameters=db_record.parameters,
            confidence=db_record.confidence,
            confidence_level=db_record.confidence_level,
            reasoning=db_record.reasoning,
            sap_context=db_record.sap_context,
            status=db_record.status,
            created_at=db_record.created_at,
            approver_id=db_record.approver_id,
            approved_at=db_record.approved_at,
            rejection_reason=db_record.rejection_reason
        )
