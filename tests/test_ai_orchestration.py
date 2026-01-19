"""Tests for AI orchestration."""
import pytest
from unittest.mock import Mock, patch
from backend.ai_orchestration.intent_classifier import IntentClassifier
from backend.ai_orchestration.recommendation_engine import RecommendationEngine
from backend.shared.models import CustomerMessage, ConfidenceLevel
from backend.shared.exceptions import HostileInputException, AmbiguousIntentException, LowConfidenceException


@pytest.fixture
def intent_classifier():
    """Create intent classifier instance."""
    classifier = IntentClassifier()
    classifier.client = Mock()
    return classifier


@pytest.fixture
def sample_message():
    """Create sample customer message."""
    return CustomerMessage(
        message_id="msg_123",
        channel="email",
        content="I want to check the status of my order #12345",
        language="en"
    )


def test_hostile_input_detection(intent_classifier):
    """Test detection of hostile input."""
    hostile_message = CustomerMessage(
        message_id="msg_hostile",
        channel="email",
        content="This is the worst service ever. I will sue you and your company!"
    )
    
    with pytest.raises(HostileInputException):
        intent_classifier.classify_intent(hostile_message)


@patch('backend.ai_orchestration.intent_classifier.OpenAI')
def test_intent_classification_success(mock_openai, sample_message):
    """Test successful intent classification."""
    classifier = IntentClassifier()
    
    mock_response = Mock()
    mock_response.choices = [Mock()]
    mock_response.choices[0].message.content = '{"intent": "order_status", "confidence": 0.9, "entities": {"order_id": "12345"}, "reasoning": "Customer asking about order"}'
    
    classifier.client.chat.completions.create = Mock(return_value=mock_response)
    
    result = classifier.classify_intent(sample_message)
    
    assert result.intent == "order_status"
    assert result.confidence == 0.9
    assert result.confidence_level == ConfidenceLevel.HIGH


def test_low_confidence_recommendation():
    """Test that low confidence recommendations are rejected."""
    engine = RecommendationEngine()
    engine.client = Mock()
    
    from backend.shared.models import IntentClassification
    
    low_intent = IntentClassification(
        intent="unknown",
        confidence=0.4,
        confidence_level=ConfidenceLevel.LOW,
        entities={}
    )
    
    with pytest.raises(LowConfidenceException):
        engine.generate_recommendation(low_intent)
