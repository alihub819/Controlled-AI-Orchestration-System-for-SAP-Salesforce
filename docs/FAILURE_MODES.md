# Failure Mode Handling

This document describes how the system handles various failure modes as specified in the PRD.

## 1. SAP Unavailable

### Detection
- HTTP request timeouts
- Connection errors
- Service unavailable responses (5xx)

### Handling
1. **Graceful Degradation**
   - Check cache for previously retrieved data
   - If cached data exists, return it marked as `is_stale: true`
   - Continue with recommendation generation using stale data
   - Log escalation event

2. **Escalation**
   - Create escalation event with reason: `sap_unavailable`
   - Include timestamp and error details
   - Notify operations team (if monitoring configured)

3. **User Notification**
   - Frontend displays warning: "SAP data may be stale"
   - Human reviewer can see staleness indicator

### Code Location
- `backend/sap_integration/sap_client.py`
- `backend/api/main.py` (error handling)

---

## 2. Ambiguous User Intent

### Detection
- AI confidence score below medium threshold (default: 0.65)
- Multiple possible intents with similar confidence
- Missing required entities

### Handling
1. **Exception Raised**
   - `AmbiguousIntentException` raised by `IntentClassifier`
   - Prevents recommendation generation

2. **Escalation**
   - Automatic escalation event created
   - Status: `ESCALATED`
   - Requires human clarification

3. **Human Review**
   - Approval request created with `ESCALATED` status
   - Human must review and clarify intent
   - Cannot be auto-executed

### Code Location
- `backend/ai_orchestration/intent_classifier.py`
- `backend/shared/exceptions.py`

---

## 3. Hostile or Aggressive Customer Input

### Detection
- Keyword-based detection in `IntentClassifier._is_hostile()`
- Multiple hostile keywords trigger detection
- Aggressive phrases detected

### Keywords Monitored
- Legal threats: "lawsuit", "sue", "lawyer", "legal action"
- Negative sentiment: "terrible", "worst", "awful", "disgusting"
- Escalation threats: "fire", "terminate", "incompetent", "useless"
- Phrases: "i will sue", "going to sue", "worst service ever"

### Handling
1. **Immediate Escalation**
   - `HostileInputException` raised
   - AI processing skipped
   - Direct routing to human review

2. **Escalation Event**
   - Reason: `hostile_input`
   - Full message content logged
   - Priority flag set

3. **No Recommendation**
   - System does not attempt to generate recommendation
   - Human must handle manually

### Code Location
- `backend/ai_orchestration/intent_classifier.py`
- `backend/shared/exceptions.py`

---

## 4. Incomplete Data

### Detection
- Missing required fields in SAP response
- Missing required parameters for Salesforce action
- Validation failures in action parameters

### Handling
1. **Exception Raised**
   - `IncompleteDataException` with list of missing fields
   - Prevents action execution

2. **Escalation**
   - Escalation event created
   - Missing fields documented
   - Human must provide missing data

3. **Recommendation Status**
   - If detected before approval: Mark as `ESCALATED`
   - If detected during execution: Execution fails, escalation created

### Code Location
- `backend/salesforce_integration/salesforce_client.py`
- `backend/shared/exceptions.py`

---

## 5. Conflicting Data

### Detection
- Data inconsistencies between SAP and Salesforce
- Conflicting status information
- Mismatched identifiers

### Handling
1. **Exception Raised**
   - `ConflictingDataException` with conflict details
   - Prevents automatic resolution

2. **Escalation**
   - Escalation event with conflict details
   - Human must resolve conflict
   - Cannot auto-execute

3. **Documentation**
   - All conflicting values logged
   - Source of each value recorded

### Code Location
- `backend/shared/exceptions.py`
- `backend/api/main.py` (validation logic)

---

## 6. Low Confidence

### Detection
- AI confidence score below medium threshold
- Confidence level: `LOW`

### Handling
1. **Automatic Escalation**
   - Approval request created with status: `ESCALATED`
   - Cannot be auto-approved
   - Requires explicit human review

2. **No Auto-Execution**
   - Low confidence actions never executed automatically
   - Even if approved, flagged for extra review

3. **Recommendation Generation**
   - Recommendation may still be generated (if possible)
   - But marked as low confidence
   - Human must validate before execution

### Code Location
- `backend/approval_workflow/approval_service.py`
- `backend/ai_orchestration/recommendation_engine.py`

---

## Escalation Workflow

All failure modes result in escalation:

```
Failure Detected
    ↓
Escalation Event Created
    ↓
Audit Log Entry
    ↓
Human Notification (via Frontend)
    ↓
Human Review & Resolution
    ↓
Resolution Logged
```

## Monitoring & Alerts

### Recommended Monitoring
1. **Escalation Rate**
   - Track escalation frequency by reason
   - Alert if escalation rate exceeds threshold

2. **SAP Availability**
   - Monitor SAP uptime
   - Alert on extended downtime

3. **Low Confidence Rate**
   - Track percentage of low confidence recommendations
   - May indicate need for model retraining

4. **Execution Failure Rate**
   - Monitor failed executions
   - Alert on repeated failures

### Logging
All failure modes are logged with:
- Timestamp
- Failure reason
- Context (message_id, recommendation_id, etc.)
- Error details
- User actions (if applicable)

## Testing Failure Modes

See test files:
- `tests/test_sap_integration.py` - SAP unavailability
- `tests/test_ai_orchestration.py` - Intent classification failures
- `tests/test_approval_workflow.py` - Low confidence escalation

## Recovery Procedures

### SAP Recovery
1. System automatically retries on next request
2. Cache used during downtime
3. Manual cache refresh available (admin)

### Intent Clarification
1. Human reviews escalated request
2. Can modify parameters
3. Can approve with modifications
4. Can reject and request more information

### Data Resolution
1. Human reviews conflicting/incomplete data
2. Can manually correct in Salesforce
3. Can update SAP (via separate process)
4. Can approve action with corrected data
