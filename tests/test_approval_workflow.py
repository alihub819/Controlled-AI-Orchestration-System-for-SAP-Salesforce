"""Tests for approval workflow."""
import pytest
from datetime import datetime
from backend.approval_workflow.approval_service import ApprovalService
from backend.shared.models import (
    ActionRecommendation,
    ActionType,
    ConfidenceLevel,
    ApprovalStatus,
    UserRole
)


@pytest.fixture
def approval_service():
    """Create approval service instance."""
    # Use in-memory SQLite for testing
    import os
    os.environ['DATABASE_URL'] = 'sqlite:///:memory:'
    return ApprovalService()


@pytest.fixture
def sample_recommendation():
    """Create sample recommendation."""
    return ActionRecommendation(
        recommendation_id="rec_123",
        action_type=ActionType.CREATE_CASE,
        target_system="salesforce",
        parameters={"Subject": "Test Case", "Status": "New"},
        confidence=0.9,
        confidence_level=ConfidenceLevel.HIGH,
        reasoning="Test reasoning",
        requires_approval=True
    )


def test_create_approval_request(approval_service, sample_recommendation):
    """Test creating approval request."""
    approval = approval_service.create_approval_request(sample_recommendation)
    
    assert approval.status == ApprovalStatus.PENDING
    assert approval.recommendation_id == sample_recommendation.recommendation_id
    assert approval.action_type == ActionType.CREATE_CASE


def test_low_confidence_escalation(approval_service):
    """Test that low confidence recommendations are escalated."""
    low_confidence_rec = ActionRecommendation(
        recommendation_id="rec_low",
        action_type=ActionType.CREATE_CASE,
        target_system="salesforce",
        parameters={},
        confidence=0.5,
        confidence_level=ConfidenceLevel.LOW,
        reasoning="Low confidence",
        requires_approval=True
    )
    
    approval = approval_service.create_approval_request(low_confidence_rec)
    
    assert approval.status == ApprovalStatus.ESCALATED


def test_approve_action_manager(approval_service, sample_recommendation):
    """Test manager can approve action."""
    approval = approval_service.create_approval_request(sample_recommendation)
    
    approved = approval_service.approve_action(
        approval_id=approval.approval_id,
        approver_id="manager_123",
        approver_role=UserRole.MANAGER
    )
    
    assert approved.status == ApprovalStatus.APPROVED
    assert approved.approver_id == "manager_123"


def test_approve_action_agent_forbidden(approval_service, sample_recommendation):
    """Test agent cannot approve action."""
    approval = approval_service.create_approval_request(sample_recommendation)
    
    with pytest.raises(PermissionError):
        approval_service.approve_action(
            approval_id=approval.approval_id,
            approver_id="agent_123",
            approver_role=UserRole.AGENT
        )


def test_reject_action(approval_service, sample_recommendation):
    """Test rejecting an action."""
    approval = approval_service.create_approval_request(sample_recommendation)
    
    rejected = approval_service.reject_action(
        approval_id=approval.approval_id,
        approver_id="manager_123",
        rejection_reason="Not appropriate"
    )
    
    assert rejected.status == ApprovalStatus.REJECTED
    assert rejected.rejection_reason == "Not appropriate"


def test_validate_approval_for_execution(approval_service, sample_recommendation):
    """Test validation before execution."""
    approval = approval_service.create_approval_request(sample_recommendation)
    
    # Should fail - not approved yet
    with pytest.raises(Exception):
        approval_service.validate_approval_for_execution(approval.approval_id)
    
    # Approve it
    approval_service.approve_action(
        approval_id=approval.approval_id,
        approver_id="manager_123",
        approver_role=UserRole.MANAGER
    )
    
    # Now should succeed
    validated = approval_service.validate_approval_for_execution(approval.approval_id)
    assert validated.status == ApprovalStatus.APPROVED
