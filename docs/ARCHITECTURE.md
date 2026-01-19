# System Architecture

## Overview

The Controlled AI Orchestration System is designed with a **strict separation of concerns** to ensure that AI can only recommend actions, never execute them autonomously.

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                    Frontend (React)                         │
│              Approval Interface & Dashboard                 │
└───────────────────────┬─────────────────────────────────────┘
                        │ HTTP/REST
┌───────────────────────▼─────────────────────────────────────┐
│                    API Gateway (FastAPI)                     │
│              /api/v1/process-message                         │
│              /api/v1/approvals/*                             │
│              /api/v1/audit-logs/*                           │
└───────┬───────────────┬───────────────┬─────────────────────┘
        │               │               │
┌───────▼──────┐ ┌──────▼──────┐ ┌─────▼──────────────┐
│ AI           │ │ SAP         │ │ Salesforce         │
│ Orchestration│ │ Integration │ │ Integration        │
│              │ │ (Read-Only) │ │ (Controlled Write) │
└───────┬──────┘ └──────────────┘ └─────┬──────────────┘
        │                                │
        └────────────┬───────────────────┘
                     │
        ┌────────────▼────────────┐
        │  Approval Workflow      │
        │  (Human Gate)           │
        └────────────┬────────────┘
                     │
        ┌────────────▼────────────┐
        │  Audit Logging          │
        │  (Immutable)            │
        └─────────────────────────┘
```

## Component Responsibilities

### 1. API Gateway (`backend/api/main.py`)

**Responsibilities:**
- Receives customer messages
- Orchestrates the entire workflow
- Enforces authentication and authorization
- Provides REST endpoints for frontend

**Key Endpoints:**
- `POST /api/v1/process-message` - Main orchestration endpoint
- `GET /api/v1/approvals/pending` - List pending approvals
- `POST /api/v1/approvals/{id}/approve` - Approve action
- `POST /api/v1/approvals/{id}/execute` - Execute approved action
- `GET /api/v1/audit-logs` - Query audit logs

### 2. AI Orchestration Layer

#### Intent Classifier (`backend/ai_orchestration/intent_classifier.py`)

**Responsibilities:**
- Classifies customer intent from communications
- Detects hostile/aggressive language
- Provides confidence scores
- Raises exceptions for ambiguous intent

**Output:** `IntentClassification` with confidence level

#### Recommendation Engine (`backend/ai_orchestration/recommendation_engine.py`)

**Responsibilities:**
- Generates action recommendations based on intent
- Incorporates SAP context data
- Provides reasoning for recommendations
- **NEVER executes actions directly**

**Output:** `ActionRecommendation` (always requires approval)

### 3. SAP Integration (`backend/sap_integration/sap_client.py`)

**Responsibilities:**
- **READ-ONLY** access to SAP
- Stock availability checks
- Order status lookup
- Delivery status lookup
- Graceful degradation on downtime
- Caching for performance

**Security:**
- Write operations are explicitly prevented
- Methods like `create_order()`, `update_order()` raise exceptions

### 4. Salesforce Integration (`backend/salesforce_integration/salesforce_client.py`)

**Responsibilities:**
- Controlled write operations
- Case creation (post-approval)
- Task creation (post-approval)
- Ownership assignment (post-approval)
- Workflow triggering (post-approval)

**Security:**
- Requires `approval_id` and `approver_id` for all writes
- Only standard Salesforce objects
- No custom UI development

### 5. Approval Workflow (`backend/approval_workflow/approval_service.py`)

**Responsibilities:**
- Manages approval requests
- Role-based permission checks
- Automatic escalation for low confidence
- Validation before execution

**Roles:**
- **Agent**: Can review, cannot approve
- **Manager**: Can approve and execute
- **Admin**: Full access + audit log queries

**Workflow:**
1. Recommendation → Approval Request (PENDING)
2. Low Confidence → Automatic ESCALATION
3. Manager/Admin → APPROVE
4. Execution → Requires validated approval

### 6. Audit Logging (`backend/audit_logging/audit_service.py`)

**Responsibilities:**
- Immutable logging of all events
- Cryptographic signatures for tamper resistance
- Hash chain for integrity verification
- Queryable audit trail

**Logged Events:**
- AI recommendations
- Approval requests
- Approval decisions (approve/reject)
- Action executions
- Escalations

## Control Flow

### Normal Flow (High Confidence)

```
1. Customer Message Received
   ↓
2. AI Classifies Intent (HIGH confidence)
   ↓
3. SAP Data Retrieved (read-only)
   ↓
4. AI Generates Recommendation
   ↓
5. Approval Request Created (PENDING)
   ↓
6. Human Reviews in Frontend
   ↓
7. Manager Approves
   ↓
8. Action Executed in Salesforce
   ↓
9. Audit Log Recorded
```

### Escalation Flow (Low Confidence)

```
1. Customer Message Received
   ↓
2. AI Classifies Intent (LOW confidence)
   ↓
3. Recommendation Generated (if possible)
   ↓
4. Approval Request Created (ESCALATED)
   ↓
5. Human Must Review (cannot auto-execute)
   ↓
6. Manager Reviews & Decides
   ↓
7. If Approved → Execute
   ↓
8. Audit Log Recorded
```

## Failure Mode Handling

### 1. SAP Unavailable

**Handling:**
- Use cached data if available
- Mark response as "stale"
- Continue with recommendation (if possible)
- Log escalation event

### 2. Ambiguous Intent

**Handling:**
- Raise `AmbiguousIntentException`
- Create escalation event
- Require human clarification
- No recommendation generated

### 3. Hostile Input

**Handling:**
- Detect aggressive language
- Raise `HostileInputException`
- Create escalation event
- Skip AI processing
- Route to human immediately

### 4. Low Confidence

**Handling:**
- Automatic escalation
- Approval status = ESCALATED
- Require explicit human review
- Never auto-execute

### 5. Incomplete/Conflicting Data

**Handling:**
- Raise `IncompleteDataException` or `ConflictingDataException`
- Create escalation event
- Require human resolution

## Security Model

### Principle of Least Privilege

- **SAP**: Read-only at API level
- **Salesforce**: Write requires approval validation
- **AI**: Recommendation only, no execution capability
- **Audit**: Immutable, cryptographically signed

### Approval Gates

1. **Recommendation Gate**: AI can only recommend
2. **Approval Gate**: Human must approve
3. **Role Gate**: Only Manager/Admin can approve
4. **Validation Gate**: Approval must be validated before execution

### Audit Trail

- Every event is logged
- Logs are cryptographically signed
- Hash chain prevents tampering
- Queryable for compliance audits

## Data Flow

### Customer Message → Recommendation

```
CustomerMessage
  → IntentClassifier.classify_intent()
  → IntentClassification
  → SAPClient.get_order_status() [if needed]
  → RecommendationEngine.generate_recommendation()
  → ActionRecommendation
```

### Recommendation → Execution

```
ActionRecommendation
  → ApprovalService.create_approval_request()
  → ApprovalRequest (PENDING)
  → [Human Review in Frontend]
  → ApprovalService.approve_action()
  → ApprovalRequest (APPROVED)
  → ApprovalService.validate_approval_for_execution()
  → SalesforceClient.execute_action()
  → ExecutedAction
```

## Technology Stack

- **Backend**: Python 3.9+, FastAPI
- **AI**: OpenAI GPT-4 (configurable)
- **Database**: PostgreSQL (for audit logs & approvals)
- **Cache**: Redis (for SAP data caching)
- **Frontend**: React 18+
- **Authentication**: JWT (to be implemented)
- **Cryptography**: RSA-2048 for audit log signatures

## Scalability Considerations

- **Stateless API**: Can scale horizontally
- **Caching**: SAP responses cached to reduce load
- **Async Processing**: Can be extended with Celery for background tasks
- **Database**: Indexed for query performance

## Compliance & Audit

- **Immutable Logs**: Cannot be modified after creation
- **Cryptographic Signatures**: Tamper detection
- **Hash Chain**: Ensures log sequence integrity
- **Retention**: 7 years (configurable)
- **Query API**: Admin-only access to audit logs
