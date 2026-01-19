"""AI Intent Classification Service."""
import os
import json
from typing import Dict, Any, Optional
from openai import OpenAI
import structlog

from backend.shared.models import (
    CustomerMessage,
    IntentClassification,
    ConfidenceLevel,
    FailureMode
)
from backend.shared.config import settings
from backend.shared.exceptions import (
    AmbiguousIntentException,
    HostileInputException
)

logger = structlog.get_logger()


class IntentClassifier:
    """Classifies customer intent from communications."""
    
    def __init__(self):
        self.client = OpenAI(api_key=settings.AI_API_KEY)
        self.model = settings.AI_MODEL
        self.high_threshold = settings.CONFIDENCE_HIGH
        self.medium_threshold = settings.CONFIDENCE_MEDIUM
        
    def classify_intent(self, message: CustomerMessage) -> IntentClassification:
        """
        Classify customer intent from message.
        
        Returns IntentClassification with confidence score.
        Raises exceptions for failure modes.
        """
        logger.info("classifying_intent", message_id=message.message_id)
        
        # Check for hostile input
        if self._is_hostile(message.content):
            logger.warning("hostile_input_detected", message_id=message.message_id)
            raise HostileInputException()
        
        # Classify intent using AI
        try:
            classification = self._call_ai_classifier(message)
            
            # Check for ambiguous intent
            if classification.confidence < self.medium_threshold:
                logger.warning(
                    "ambiguous_intent",
                    message_id=message.message_id,
                    confidence=classification.confidence
                )
                raise AmbiguousIntentException(
                    f"Intent confidence {classification.confidence} is below medium threshold"
                )
            
            logger.info(
                "intent_classified",
                message_id=message.message_id,
                intent=classification.intent,
                confidence=classification.confidence
            )
            
            return classification
            
        except Exception as e:
            logger.error("intent_classification_failed", error=str(e))
            raise
    
    def _is_hostile(self, content: str) -> bool:
        """Detect hostile or aggressive language."""
        hostile_keywords = [
            "lawsuit", "sue", "lawyer", "legal action",
            "terrible", "worst", "awful", "disgusting",
            "fire", "terminate", "incompetent", "useless"
        ]
        
        content_lower = content.lower()
        hostile_count = sum(1 for keyword in hostile_keywords if keyword in content_lower)
        
        # If multiple hostile keywords or very aggressive tone
        return hostile_count >= 2 or any(phrase in content_lower for phrase in [
            "i will sue", "going to sue", "legal action",
            "worst service ever", "terrible company"
        ])
    
    def _call_ai_classifier(self, message: CustomerMessage) -> IntentClassification:
        """Call AI model to classify intent."""
        prompt = self._build_classification_prompt(message)
        
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": self._get_system_prompt()},
                {"role": "user", "content": prompt}
            ],
            temperature=settings.AI_TEMPERATURE,
            max_tokens=settings.AI_MAX_TOKENS,
            response_format={"type": "json_object"}
        )
        
        result = json.loads(response.choices[0].message.content)
        
        confidence = float(result.get("confidence", 0.0))
        confidence_level = self._determine_confidence_level(confidence)
        
        return IntentClassification(
            intent=result.get("intent", "unknown"),
            confidence=confidence,
            confidence_level=confidence_level,
            entities=result.get("entities", {}),
            reasoning=result.get("reasoning")
        )
    
    def _get_system_prompt(self) -> str:
        """System prompt for intent classification."""
        return """You are an AI assistant that classifies customer service intents.
        
Your task is to:
1. Identify the primary intent (e.g., "order_status", "refund_request", "product_inquiry", "complaint")
2. Extract relevant entities (order numbers, product IDs, dates, etc.)
3. Provide a confidence score between 0.0 and 1.0
4. Explain your reasoning

Return your response as JSON with:
{
    "intent": "string",
    "confidence": 0.0-1.0,
    "entities": {},
    "reasoning": "string"
}"""
    
    def _build_classification_prompt(self, message: CustomerMessage) -> str:
        """Build prompt for classification."""
        return f"""Classify the following customer message:

Channel: {message.channel}
Language: {message.language or 'auto-detect'}
Content: {message.content}

Provide intent classification with confidence score."""
    
    def _determine_confidence_level(self, confidence: float) -> ConfidenceLevel:
        """Determine confidence level from score."""
        if confidence >= self.high_threshold:
            return ConfidenceLevel.HIGH
        elif confidence >= self.medium_threshold:
            return ConfidenceLevel.MEDIUM
        else:
            return ConfidenceLevel.LOW
