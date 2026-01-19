"""Immutable Audit Logging Service."""
import json
import hashlib
from datetime import datetime
from typing import Optional, List, Dict, Any
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.backends import default_backend
import structlog
from sqlalchemy import create_engine, Column, String, DateTime, JSON, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

from backend.shared.models import (
    AuditLogEntry,
    ActionType,
    ApprovalRequest,
    ExecutedAction,
    ActionRecommendation
)
from backend.shared.config import settings

logger = structlog.get_logger()

Base = declarative_base()


class AuditLogDB(Base):
    """Database model for audit logs."""
    __tablename__ = "audit_logs"
    
    log_id = Column(String, primary_key=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    event_type = Column(String, nullable=False, index=True)
    user_id = Column(String, index=True)
    recommendation_id = Column(String, index=True)
    approval_id = Column(String, index=True)
    execution_id = Column(String, index=True)
    action_type = Column(String)
    details = Column(JSON, nullable=False)
    confidence_score = Column(String)  # Stored as string to preserve precision
    signature = Column(Text, nullable=False)  # Cryptographic signature
    hash_chain = Column(String)  # For tamper detection


class AuditService:
    """
    Immutable Audit Logging Service.
    
    All events are logged with cryptographic signatures for tamper resistance.
    """
    
    def __init__(self):
        self.engine = create_engine(settings.DATABASE_URL, echo=settings.DATABASE_ECHO)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)
        
        # Generate or load signing key
        self._signing_key = self._get_or_create_signing_key()
    
    def log_recommendation(
        self,
        recommendation: ActionRecommendation,
        user_id: Optional[str] = None
    ) -> AuditLogEntry:
        """Log AI recommendation."""
        entry = AuditLogEntry(
            log_id=self._generate_log_id(),
            event_type="ai_recommendation",
            user_id=user_id,
            recommendation_id=recommendation.recommendation_id,
            action_type=recommendation.action_type,
            details={
                "action_type": recommendation.action_type.value,
                "target_system": recommendation.target_system,
                "parameters": recommendation.parameters,
                "reasoning": recommendation.reasoning,
                "confidence_level": recommendation.confidence_level.value
            },
            confidence_score=recommendation.confidence
        )
        
        return self._save_log_entry(entry)
    
    def log_approval_request(
        self,
        approval: ApprovalRequest,
        user_id: Optional[str] = None
    ) -> AuditLogEntry:
        """Log approval request creation."""
        entry = AuditLogEntry(
            log_id=self._generate_log_id(),
            event_type="approval_request_created",
            user_id=user_id,
            recommendation_id=approval.recommendation_id,
            approval_id=approval.approval_id,
            action_type=approval.action_type,
            details={
                "action_type": approval.action_type.value,
                "parameters": approval.parameters,
                "confidence_level": approval.confidence_level.value,
                "status": approval.status.value
            },
            confidence_score=approval.confidence
        )
        
        return self._save_log_entry(entry)
    
    def log_approval(
        self,
        approval: ApprovalRequest,
        approver_id: str
    ) -> AuditLogEntry:
        """Log approval decision."""
        entry = AuditLogEntry(
            log_id=self._generate_log_id(),
            event_type="action_approved",
            user_id=approver_id,
            recommendation_id=approval.recommendation_id,
            approval_id=approval.approval_id,
            action_type=approval.action_type,
            details={
                "action_type": approval.action_type.value,
                "parameters": approval.parameters,
                "approver_id": approver_id,
                "approved_at": approval.approved_at.isoformat() if approval.approved_at else None
            },
            confidence_score=approval.confidence
        )
        
        return self._save_log_entry(entry)
    
    def log_rejection(
        self,
        approval: ApprovalRequest,
        approver_id: str,
        rejection_reason: str
    ) -> AuditLogEntry:
        """Log rejection decision."""
        entry = AuditLogEntry(
            log_id=self._generate_log_id(),
            event_type="action_rejected",
            user_id=approver_id,
            recommendation_id=approval.recommendation_id,
            approval_id=approval.approval_id,
            action_type=approval.action_type,
            details={
                "action_type": approval.action_type.value,
                "rejection_reason": rejection_reason,
                "approver_id": approver_id
            },
            confidence_score=approval.confidence
        )
        
        return self._save_log_entry(entry)
    
    def log_execution(
        self,
        execution: ExecutedAction
    ) -> AuditLogEntry:
        """Log action execution."""
        entry = AuditLogEntry(
            log_id=self._generate_log_id(),
            event_type="action_executed",
            user_id=execution.executed_by,
            approval_id=execution.approval_id,
            execution_id=execution.execution_id,
            action_type=execution.action_type,
            details={
                "action_type": execution.action_type.value,
                "target_system": execution.target_system,
                "parameters": execution.parameters,
                "result": execution.result,
                "success": execution.success,
                "error": execution.error
            }
        )
        
        return self._save_log_entry(entry)
    
    def log_escalation(
        self,
        escalation_reason: str,
        recommendation_id: Optional[str] = None,
        message_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None
    ) -> AuditLogEntry:
        """Log escalation event."""
        entry = AuditLogEntry(
            log_id=self._generate_log_id(),
            event_type="escalation",
            recommendation_id=recommendation_id,
            details={
                "escalation_reason": escalation_reason,
                "message_id": message_id,
                **(details or {})
            }
        )
        
        return self._save_log_entry(entry)
    
    def query_logs(
        self,
        event_type: Optional[str] = None,
        user_id: Optional[str] = None,
        recommendation_id: Optional[str] = None,
        approval_id: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: int = 100
    ) -> List[AuditLogEntry]:
        """Query audit logs with filters."""
        session = self.Session()
        try:
            query = session.query(AuditLogDB)
            
            if event_type:
                query = query.filter_by(event_type=event_type)
            if user_id:
                query = query.filter_by(user_id=user_id)
            if recommendation_id:
                query = query.filter_by(recommendation_id=recommendation_id)
            if approval_id:
                query = query.filter_by(approval_id=approval_id)
            if start_date:
                query = query.filter(AuditLogDB.timestamp >= start_date)
            if end_date:
                query = query.filter(AuditLogDB.timestamp <= end_date)
            
            query = query.order_by(AuditLogDB.timestamp.desc()).limit(limit)
            
            db_records = query.all()
            return [self._db_to_model(record) for record in db_records]
        finally:
            session.close()
    
    def verify_log_integrity(self, log_id: str) -> bool:
        """Verify that a log entry has not been tampered with."""
        session = self.Session()
        try:
            db_record = session.query(AuditLogDB).filter_by(log_id=log_id).first()
            if not db_record:
                return False
            
            # Recreate the signed data
            log_data = self._create_log_data_string(db_record)
            signature = db_record.signature.encode()
            
            # Verify signature
            try:
                self._signing_key.verify(
                    signature,
                    log_data.encode(),
                    padding.PSS(
                        mgf=padding.MGF1(hashes.SHA256()),
                        salt_length=padding.PSS.MAX_LENGTH
                    ),
                    hashes.SHA256()
                )
                return True
            except Exception:
                return False
        finally:
            session.close()
    
    def _save_log_entry(self, entry: AuditLogEntry) -> AuditLogEntry:
        """Save log entry with cryptographic signature."""
        # Create data string for signing
        log_data = json.dumps({
            "log_id": entry.log_id,
            "timestamp": entry.timestamp.isoformat(),
            "event_type": entry.event_type,
            "user_id": entry.user_id,
            "recommendation_id": entry.recommendation_id,
            "approval_id": entry.approval_id,
            "execution_id": entry.execution_id,
            "action_type": entry.action_type.value if entry.action_type else None,
            "details": entry.details,
            "confidence_score": str(entry.confidence_score) if entry.confidence_score else None
        }, sort_keys=True)
        
        # Generate signature
        signature = self._sign_data(log_data)
        
        # Get previous hash for chain
        previous_hash = self._get_latest_hash()
        
        # Create hash chain entry
        hash_chain = hashlib.sha256(
            f"{previous_hash}:{log_data}".encode()
        ).hexdigest()
        
        entry.signature = signature
        
        # Save to database
        session = self.Session()
        try:
            db_record = AuditLogDB(
                log_id=entry.log_id,
                timestamp=entry.timestamp,
                event_type=entry.event_type,
                user_id=entry.user_id,
                recommendation_id=entry.recommendation_id,
                approval_id=entry.approval_id,
                execution_id=entry.execution_id,
                action_type=entry.action_type.value if entry.action_type else None,
                details=entry.details,
                confidence_score=str(entry.confidence_score) if entry.confidence_score else None,
                signature=signature,
                hash_chain=hash_chain
            )
            session.add(db_record)
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error("failed_to_save_audit_log", error=str(e))
            raise
        finally:
            session.close()
        
        return entry
    
    def _create_log_data_string(self, db_record: AuditLogDB) -> str:
        """Create data string from database record."""
        return json.dumps({
            "log_id": db_record.log_id,
            "timestamp": db_record.timestamp.isoformat(),
            "event_type": db_record.event_type,
            "user_id": db_record.user_id,
            "recommendation_id": db_record.recommendation_id,
            "approval_id": db_record.approval_id,
            "execution_id": db_record.execution_id,
            "action_type": db_record.action_type,
            "details": db_record.details,
            "confidence_score": db_record.confidence_score
        }, sort_keys=True)
    
    def _sign_data(self, data: str) -> str:
        """Sign data with private key."""
        signature = self._signing_key.sign(
            data.encode(),
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=padding.PSS.MAX_LENGTH
            ),
            hashes.SHA256()
        )
        return signature.hex()
    
    def _get_latest_hash(self) -> str:
        """Get hash of latest log entry for chain."""
        session = self.Session()
        try:
            latest = session.query(AuditLogDB).order_by(
                AuditLogDB.timestamp.desc()
            ).first()
            if latest:
                return latest.hash_chain
            return "0" * 64  # Genesis hash
        finally:
            session.close()
    
    def _generate_log_id(self) -> str:
        """Generate unique log ID."""
        import uuid
        return f"log_{uuid.uuid4()}"
    
    def _get_or_create_signing_key(self):
        """Get or create RSA signing key."""
        # In production, load from secure key storage
        # For now, generate a new key (should be persisted)
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
            backend=default_backend()
        )
        return private_key
    
    def _db_to_model(self, db_record: AuditLogDB) -> AuditLogEntry:
        """Convert database record to model."""
        return AuditLogEntry(
            log_id=db_record.log_id,
            timestamp=db_record.timestamp,
            event_type=db_record.event_type,
            user_id=db_record.user_id,
            recommendation_id=db_record.recommendation_id,
            approval_id=db_record.approval_id,
            execution_id=db_record.execution_id,
            action_type=ActionType(db_record.action_type) if db_record.action_type else None,
            details=db_record.details,
            confidence_score=float(db_record.confidence_score) if db_record.confidence_score else None,
            signature=db_record.signature
        )
