# Deployment Guide

## Prerequisites

- Docker & Docker Compose
- PostgreSQL 15+ (or use Docker)
- Redis (or use Docker)
- Python 3.9+ (for local development)
- Node.js 18+ (for frontend development)

## Quick Start with Docker

1. **Clone and Setup**
   ```bash
   cd /path/to/project
   cp .env.example .env
   # Edit .env with your credentials
   ```

2. **Start Services**
   ```bash
   docker-compose up -d
   ```

3. **Access Application**
   - Frontend: http://localhost:3000
   - Backend API: http://localhost:8000
   - API Docs: http://localhost:8000/docs

## Manual Setup

### Backend Setup

1. **Create Virtual Environment**
   ```bash
   cd backend
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

2. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure Environment**
   ```bash
   cp ../.env.example ../.env
   # Edit .env with your credentials
   ```

4. **Initialize Database**
   ```bash
   # Database tables are created automatically on first run
   # Or use Alembic for migrations:
   alembic upgrade head
   ```

5. **Run Backend**
   ```bash
   cd backend/api
   python main.py
   # Or: uvicorn backend.api.main:app --reload
   ```

### Frontend Setup

1. **Install Dependencies**
   ```bash
   cd frontend
   npm install
   ```

2. **Configure Environment**
   ```bash
   # Create .env file
   echo "VITE_API_URL=http://localhost:8000" > .env
   ```

3. **Run Frontend**
   ```bash
   npm run dev
   ```

## Production Deployment

### Backend Production

1. **Use Production WSGI Server**
   ```bash
   gunicorn backend.api.main:app -w 4 -k uvicorn.workers.UvicornWorker
   ```

2. **Environment Variables**
   - Set `DEBUG=false`
   - Use strong `SECRET_KEY`
   - Configure production database
   - Set up proper SSL/TLS

3. **Database Migrations**
   ```bash
   alembic upgrade head
   ```

### Frontend Production

1. **Build for Production**
   ```bash
   cd frontend
   npm run build
   ```

2. **Serve Static Files**
   - Use Nginx or similar
   - Serve from `frontend/dist/`
   - Configure API proxy

### Docker Production

1. **Build Images**
   ```bash
   docker-compose -f docker-compose.prod.yml build
   ```

2. **Run with Production Config**
   ```bash
   docker-compose -f docker-compose.prod.yml up -d
   ```

## Environment Configuration

### Required Variables

```bash
# SAP (Read-Only)
SAP_BASE_URL=https://your-sap-instance.com
SAP_CLIENT_ID=your_client_id
SAP_CLIENT_SECRET=your_client_secret

# Salesforce
SALESFORCE_INSTANCE_URL=https://yourinstance.salesforce.com
SALESFORCE_CLIENT_ID=your_client_id
SALESFORCE_CLIENT_SECRET=your_client_secret
SALESFORCE_USERNAME=your_username
SALESFORCE_PASSWORD=your_password

# AI
AI_API_KEY=your_openai_api_key
AI_MODEL=gpt-4

# Database
DATABASE_URL=postgresql://user:pass@host:5432/dbname

# Security
SECRET_KEY=strong-random-key-here
```

## Database Setup

### PostgreSQL

1. **Create Database**
   ```sql
   CREATE DATABASE audit_db;
   CREATE USER user WITH PASSWORD 'pass';
   GRANT ALL PRIVILEGES ON DATABASE audit_db TO user;
   ```

2. **Tables Created Automatically**
   - Tables are created on first run via SQLAlchemy
   - Or use Alembic migrations

### Redis (Optional)

Used for caching SAP responses:
```bash
redis-server
# Or use Docker: docker run -d -p 6379:6379 redis:7-alpine
```

## Security Checklist

- [ ] Change `SECRET_KEY` in production
- [ ] Use HTTPS/TLS for all connections
- [ ] Configure CORS properly
- [ ] Set up proper authentication (JWT)
- [ ] Use environment variables for secrets
- [ ] Enable database SSL
- [ ] Configure firewall rules
- [ ] Set up monitoring and alerts
- [ ] Regular security updates

## Monitoring

### Health Checks

- Backend: `GET /` returns `{"status": "healthy"}`
- Database: Connection pool status
- Redis: Connection status

### Logging

- Structured logging via `structlog`
- Logs to stdout (capture with Docker/logging service)
- Audit logs in database

### Metrics (To Implement)

- Request rate
- Error rate
- Approval processing time
- Escalation rate
- SAP availability

## Scaling

### Horizontal Scaling

- Backend API is stateless → can scale horizontally
- Use load balancer (Nginx, HAProxy)
- Shared database and Redis

### Database Scaling

- Read replicas for audit log queries
- Connection pooling
- Index optimization

## Backup & Recovery

### Database Backups

```bash
# Backup
pg_dump audit_db > backup.sql

# Restore
psql audit_db < backup.sql
```

### Audit Log Retention

- Configured via `AUDIT_LOG_RETENTION_DAYS` (default: 7 years)
- Implement archival for old logs
- Ensure compliance with retention policies

## Troubleshooting

### Common Issues

1. **Database Connection Failed**
   - Check `DATABASE_URL`
   - Verify PostgreSQL is running
   - Check network connectivity

2. **SAP Connection Failed**
   - Verify credentials
   - Check SAP service availability
   - Review timeout settings

3. **Salesforce Authentication Failed**
   - Verify credentials
   - Check security token
   - Verify IP restrictions

4. **AI API Errors**
   - Check API key
   - Verify rate limits
   - Check model availability

## Support

For issues or questions:
1. Check logs: `docker-compose logs backend`
2. Review documentation: `docs/`
3. Check test suite: `pytest tests/`
