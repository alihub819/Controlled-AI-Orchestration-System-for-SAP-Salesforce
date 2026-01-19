# Controlled AI Orchestration System for SAP & Salesforce

## Overview

Enterprise-grade AI system that assists customer operations by interpreting communications, reading operational data from SAP, and proposing actions in Salesforce — **without ever executing irreversible actions autonomously**.

## Core Principles (Non-Negotiable)

- ✅ AI can **recommend**, never **execute**
- ✅ SAP is **strictly read-only**
- ✅ Salesforce writes require **explicit human approval**
- ✅ Every decision is **fully auditable**

## Architecture

```
┌─────────────────┐
│  Frontend UI    │ (Approval Interface)
└────────┬────────┘
         │
┌────────▼─────────────────────────────────────┐
│         API Gateway                          │
└────────┬─────────────────────────────────────┘
         │
    ┌────┴────┬──────────────┬──────────────┐
    │         │              │              │
┌───▼───┐ ┌──▼───┐ ┌────────▼────┐ ┌──────▼──────┐
│  AI   │ │ SAP  │ │ Salesforce  │ │  Approval   │
│Orch.  │ │Read  │ │  Write      │ │  Workflow   │
└───┬───┘ └──────┘ └─────────────┘ └──────┬──────┘
    │                                      │
    └──────────────┬───────────────────────┘
                   │
            ┌──────▼──────┐
            │   Audit     │
            │   Logging   │
            └─────────────┘
```

## Project Structure

```
.
├── backend/
│   ├── api/                 # Main API gateway
│   ├── ai_orchestration/    # AI intent classification & recommendations
│   ├── sap_integration/     # SAP read-only service
│   ├── salesforce_integration/  # Salesforce controlled writes
│   ├── approval_workflow/   # Human approval system
│   ├── audit_logging/       # Immutable audit logs
│   └── shared/              # Shared utilities
├── frontend/                # React approval interface
├── docs/                    # Architecture & design docs
├── tests/                   # Integration & unit tests
└── deployment/             # Docker & deployment configs
```

## Getting Started

### Prerequisites

- Python 3.9+
- Node.js 18+
- Docker & Docker Compose
- SAP API credentials (read-only)
- Salesforce API credentials

### Installation

```bash
# Backend
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt

# Frontend
cd frontend
npm install
```

### Configuration

Copy `.env.example` to `.env` and configure:

```bash
# SAP Configuration (Read-Only)
SAP_BASE_URL=https://your-sap-instance.com
SAP_CLIENT_ID=your_client_id
SAP_CLIENT_SECRET=your_client_secret

# Salesforce Configuration
SALESFORCE_INSTANCE_URL=https://yourinstance.salesforce.com
SALESFORCE_CLIENT_ID=your_client_id
SALESFORCE_CLIENT_SECRET=your_client_secret
SALESFORCE_USERNAME=your_username
SALESFORCE_PASSWORD=your_password

# AI Configuration
AI_MODEL_PROVIDER=openai  # or anthropic, etc.
AI_API_KEY=your_api_key

# Database (for audit logs)
DATABASE_URL=postgresql://user:pass@localhost:5432/audit_db
```

### Running the System

```bash
# Start all services with Docker Compose
docker-compose up -d

# Or run individually:
# Backend API
cd backend/api
python main.py

# Frontend
cd frontend
npm start
```

## Key Features

### 1. AI Orchestration
- Intent classification from customer communications
- Confidence scoring (High/Medium/Low)
- Automatic escalation for low confidence

### 2. SAP Integration (Read-Only)
- Stock availability checks
- Order status lookup
- Delivery status lookup
- Graceful degradation on downtime

### 3. Salesforce Integration (Controlled Writes)
- Case creation (post-approval)
- Task creation (post-approval)
- Ownership assignment (post-approval)
- Standard workflow triggers only

### 4. Human Approval Workflow
- Role-based permissions (Agent/Manager/Admin)
- Approval interface with recommendation details
- Explicit approval required for all writes

### 5. Audit & Compliance
- Immutable, tamper-resistant logs
- Full traceability of all decisions
- Queryable audit trail

## Security & Compliance

- All write actions require explicit human approval
- SAP access is read-only at the API level
- Audit logs are cryptographically signed
- Role-based access control enforced

## Testing

```bash
# Run all tests
pytest tests/

# Run specific test suite
pytest tests/test_approval_workflow.py
```

## License

Proprietary - Enterprise Use Only
