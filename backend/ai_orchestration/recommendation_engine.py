"""AI Recommendation Engine - Generates action recommendations."""
import json
from typing import Dict, Any, Optional
from openai import OpenAI
import structlog
from datetime import datetime
import uuid

from backend.shared.models import (
    IntentClassification,
    SAPDataResponse,
    ActionRecommendation,
    ActionType,
    ConfidenceLevel
)
from backend.shared.config import settings
from backend.shared.exceptions import LowConfidenceException

logger = structlog.get_logger()


class RecommendationEngine:
    """Generates action recommendations based on intent and SAP data."""
    
    def __init__(self):
        self.client = OpenAI(api_key=settings.AI_API_KEY)
        self.model = settings.AI_MODEL
        
    def generate_recommendation(
        self,
        intent: IntentClassification,
        sap_data: Optional[SAPDataResponse] = None
    ) -> ActionRecommendation:
        """
        Generate action recommendation.
        
        IMPORTANT: This only generates recommendations.
        Execution requires explicit human approval.
        """
        logger.info("generating_recommendation", intent=intent.intent)
        
        # Never execute if confidence is low
        if intent.confidence_level == ConfidenceLevel.LOW:
            logger.warning("low_confidence_no_recommendation", confidence=intent.confidence)
            raise LowConfidenceException(intent.confidence, settings.CONFIDENCE_MEDIUM)
        
        recommendation = self._call_ai_recommender(intent, sap_data)
        
        # Ensure recommendation always requires approval
        recommendation.requires_approval = True
        recommendation.sap_context = sap_data
        
        logger.info(
            "recommendation_generated",
            recommendation_id=recommendation.recommendation_id,
            action_type=recommendation.action_type,
            confidence=recommendation.confidence
        )
        
        return recommendation
    
    def _call_ai_recommender(
        self,
        intent: IntentClassification,
        sap_data: Optional[SAPDataResponse]
    ) -> ActionRecommendation:
        """Call AI to generate recommendation."""
        prompt = self._build_recommendation_prompt(intent, sap_data)
        
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": self._get_recommender_system_prompt()},
                {"role": "user", "content": prompt}
            ],
            temperature=settings.AI_TEMPERATURE,
            max_tokens=settings.AI_MAX_TOKENS,
            response_format={"type": "json_object"}
        )
        
        result = json.loads(response.choices[0].message.content)
        
        # Map intent to action type
        action_type = self._map_intent_to_action(intent.intent, result)
        
        confidence = float(result.get("confidence", intent.confidence))
        confidence_level = self._determine_confidence_level(confidence)
        
        return ActionRecommendation(
            recommendation_id=str(uuid.uuid4()),
            action_type=action_type,
            target_system="salesforce",
            parameters=result.get("parameters", {}),
            confidence=confidence,
            confidence_level=confidence_level,
            reasoning=result.get("reasoning", ""),
            requires_approval=True  # Always true
        )
    
    def _get_recommender_system_prompt(self) -> str:
        """System prompt for recommendation generation."""
        return """You are an AI assistant that recommends actions in Salesforce based on customer intent.

CRITICAL RULES:
1. You can ONLY recommend actions, NEVER execute them
2. All recommendations require human approval
3. Only recommend standard Salesforce actions: create_case, create_task, assign_ownership, trigger_workflow
4. Provide clear reasoning for your recommendation
5. Include all necessary parameters for the action

Return JSON:
{
    "action_type": "create_case|create_task|assign_ownership|trigger_workflow",
    "parameters": {},
    "confidence": 0.0-1.0,
    "reasoning": "string"
}"""
    
    def _build_recommendation_prompt(
        self,
        intent: IntentClassification,
        sap_data: Optional[SAPDataResponse]
    ) -> str:
        """Build prompt for recommendation."""
        prompt = f"""Based on the following intent classification, recommend a Salesforce action:

Intent: {intent.intent}
Confidence: {intent.confidence}
Entities: {json.dumps(intent.entities)}
Reasoning: {intent.reasoning or 'N/A'}
"""
        
        if sap_data:
            prompt += f"""
SAP Context:
{json.dumps(sap_data.data)}
Is Stale: {sap_data.is_stale}
"""
        
        prompt += "\nRecommend the most appropriate Salesforce action with parameters."
        
        return prompt
    
    def _map_intent_to_action(self, intent: str, result: Dict[str, Any]) -> ActionType:
        """Map intent to action type."""
        action_str = result.get("action_type", "").lower()
        
        # Validate action type
        valid_actions = {
            "create_case": ActionType.CREATE_CASE,
            "create_task": ActionType.CREATE_TASK,
            "assign_ownership": ActionType.ASSIGN_OWNERSHIP,
            "trigger_workflow": ActionType.TRIGGER_WORKFLOW
        }
        
        if action_str in valid_actions:
            return valid_actions[action_str]
        
        # Default based on intent
        intent_lower = intent.lower()
        if "complaint" in intent_lower or "issue" in intent_lower:
            return ActionType.CREATE_CASE
        elif "follow" in intent_lower or "remind" in intent_lower:
            return ActionType.CREATE_TASK
        else:
            return ActionType.CREATE_CASE
    
    def _determine_confidence_level(self, confidence: float) -> ConfidenceLevel:
        """Determine confidence level."""
        if confidence >= settings.CONFIDENCE_HIGH:
            return ConfidenceLevel.HIGH
        elif confidence >= settings.CONFIDENCE_MEDIUM:
            return ConfidenceLevel.MEDIUM
        else:
            return ConfidenceLevel.LOW
