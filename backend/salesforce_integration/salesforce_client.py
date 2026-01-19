"""Salesforce Controlled Write Integration."""
from simple_salesforce import Salesforce
import structlog
from typing import Dict, Any, Optional
import uuid

from backend.shared.models import ActionType, ExecutedAction
from backend.shared.config import settings
from backend.shared.exceptions import ApprovalRequiredException

logger = structlog.get_logger()


class SalesforceClient:
    """
    Salesforce Client with Controlled Writes.
    
    CRITICAL: All write operations require explicit approval.
    This client enforces approval checks before execution.
    """
    
    def __init__(self):
        self.instance_url = settings.SALESFORCE_INSTANCE_URL
        self.client_id = settings.SALESFORCE_CLIENT_ID
        self.client_secret = settings.SALESFORCE_CLIENT_SECRET
        self.username = settings.SALESFORCE_USERNAME
        self.password = settings.SALESFORCE_PASSWORD
        self.security_token = settings.SALESFORCE_SECURITY_TOKEN
        
        # Initialize Salesforce connection
        self.sf = Salesforce(
            username=self.username,
            password=self.password,
            security_token=self.security_token,
            client_id=self.client_id,
            client_secret=self.client_secret,
            domain='login'  # or 'test' for sandbox
        )
    
    def execute_action(
        self,
        action_type: ActionType,
        parameters: Dict[str, Any],
        approval_id: str,
        approver_id: str
    ) -> ExecutedAction:
        """
        Execute a Salesforce action.
        
        REQUIRES: approval_id and approver_id to ensure human approval.
        This method should ONLY be called after approval workflow validation.
        """
        logger.info(
            "executing_salesforce_action",
            action_type=action_type.value,
            approval_id=approval_id,
            approver_id=approver_id
        )
        
        # Double-check: approval must be provided
        if not approval_id or not approver_id:
            raise ApprovalRequiredException(
                "Approval ID and approver ID are required for execution"
            )
        
        execution_id = str(uuid.uuid4())
        
        try:
            if action_type == ActionType.CREATE_CASE:
                result = self._create_case(parameters)
            elif action_type == ActionType.CREATE_TASK:
                result = self._create_task(parameters)
            elif action_type == ActionType.ASSIGN_OWNERSHIP:
                result = self._assign_ownership(parameters)
            elif action_type == ActionType.TRIGGER_WORKFLOW:
                result = self._trigger_workflow(parameters)
            else:
                raise ValueError(f"Unsupported action type: {action_type}")
            
            logger.info(
                "action_executed_successfully",
                execution_id=execution_id,
                action_type=action_type.value
            )
            
            return ExecutedAction(
                execution_id=execution_id,
                approval_id=approval_id,
                action_type=action_type,
                target_system="salesforce",
                parameters=parameters,
                result=result,
                executed_by=approver_id,
                success=True
            )
            
        except Exception as e:
            logger.error(
                "action_execution_failed",
                execution_id=execution_id,
                error=str(e)
            )
            
            return ExecutedAction(
                execution_id=execution_id,
                approval_id=approval_id,
                action_type=action_type,
                target_system="salesforce",
                parameters=parameters,
                result={},
                executed_by=approver_id,
                success=False,
                error=str(e)
            )
    
    def _create_case(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Create a Case in Salesforce (standard object)."""
        required_fields = ["Subject", "Status"]
        self._validate_required_fields(parameters, required_fields)
        
        case_data = {
            "Subject": parameters.get("Subject"),
            "Status": parameters.get("Status", "New"),
            "Priority": parameters.get("Priority", "Medium"),
            "Origin": parameters.get("Origin", "Web"),
            "Description": parameters.get("Description", ""),
        }
        
        # Add optional fields
        if "AccountId" in parameters:
            case_data["AccountId"] = parameters["AccountId"]
        if "ContactId" in parameters:
            case_data["ContactId"] = parameters["ContactId"]
        if "OwnerId" in parameters:
            case_data["OwnerId"] = parameters["OwnerId"]
        
        result = self.sf.Case.create(case_data)
        return {"id": result["id"], "success": result["success"]}
    
    def _create_task(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Create a Task in Salesforce (standard object)."""
        required_fields = ["Subject", "Status"]
        self._validate_required_fields(parameters, required_fields)
        
        task_data = {
            "Subject": parameters.get("Subject"),
            "Status": parameters.get("Status", "Not Started"),
            "Priority": parameters.get("Priority", "Normal"),
        }
        
        # Add optional fields
        if "WhatId" in parameters:
            task_data["WhatId"] = parameters["WhatId"]  # Related to Case/Opportunity
        if "WhoId" in parameters:
            task_data["WhoId"] = parameters["WhoId"]  # Related to Contact/Lead
        if "OwnerId" in parameters:
            task_data["OwnerId"] = parameters["OwnerId"]
        if "DueDateOnly" in parameters:
            task_data["DueDateOnly"] = parameters["DueDateOnly"]
        if "Description" in parameters:
            task_data["Description"] = parameters["Description"]
        
        result = self.sf.Task.create(task_data)
        return {"id": result["id"], "success": result["success"]}
    
    def _assign_ownership(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Assign ownership of a record."""
        required_fields = ["RecordId", "OwnerId"]
        self._validate_required_fields(parameters, required_fields)
        
        record_id = parameters["RecordId"]
        owner_id = parameters["OwnerId"]
        
        # Determine object type from record ID prefix
        object_type = self._get_object_type_from_id(record_id)
        
        result = self.sf.__getattr__(object_type).update(record_id, {"OwnerId": owner_id})
        return {"success": result}
    
    def _trigger_workflow(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Trigger a standard Salesforce workflow."""
        required_fields = ["RecordId"]
        self._validate_required_fields(parameters, required_fields)
        
        record_id = parameters["RecordId"]
        object_type = self._get_object_type_from_id(record_id)
        
        # Trigger workflow by updating a field that triggers the workflow
        # This uses standard Salesforce workflow triggers
        workflow_field = parameters.get("WorkflowField", "Status")
        workflow_value = parameters.get("WorkflowValue")
        
        if not workflow_value:
            raise ValueError("WorkflowValue is required to trigger workflow")
        
        update_data = {workflow_field: workflow_value}
        result = self.sf.__getattr__(object_type).update(record_id, update_data)
        
        return {"success": result}
    
    def _get_object_type_from_id(self, record_id: str) -> str:
        """Determine Salesforce object type from record ID prefix."""
        # Salesforce ID prefixes (first 3 characters)
        prefixes = {
            "500": "Case",
            "00T": "Task",
            "001": "Account",
            "003": "Contact",
            "006": "Opportunity",
        }
        
        prefix = record_id[:3]
        return prefixes.get(prefix, "Case")  # Default to Case
    
    def _validate_required_fields(self, parameters: Dict[str, Any], required: list):
        """Validate that required fields are present."""
        missing = [field for field in required if field not in parameters or not parameters[field]]
        if missing:
            raise ValueError(f"Missing required fields: {', '.join(missing)}")
