# Service Ticket Management System

A comprehensive Django REST Framework-based ticket management system with AI integration, CSV processing capabilities, and role-based access control.

## 🚀 Features

### Core Functionality
- **Ticket Management**: Full CRUD operations for support tickets
- **Role-Based Access Control**: Associate and Manager roles with different permissions
- **AI-Powered Severity Suggestions**: Automatic ticket severity classification using OpenAI/Together AI
- **CSV Import/Export**: Bulk ticket processing and external system integration
- **Automated Workflows**: Background task processing with Celery
- **Comprehensive API Documentation**: Interactive Swagger/ReDoc documentation

### User Roles
- **Associates**: Can create, view, and edit their own tickets
- **Managers**: Full access to all tickets, can review and approve tickets, access to CSV operations

### Ticket Lifecycle
1. **Draft** → **Review** → **Pending** → **Open** → **Closed**
2. Soft delete functionality for data integrity
3. Complete audit trail with ticket history

## 🏗️ Architecture

### Technology Stack
- **Backend**: Django 5.0 + Django REST Framework
- **Database**: PostgreSQL 15
- **Authentication**: JWT tokens with djangorestframework-simplejwt
- **Task Queue**: Celery with Redis broker
- **AI Integration**: OpenAI API / Together AI
- **Documentation**: drf-spectacular (OpenAPI 3.0)
- **Testing**: pytest with comprehensive coverage
- **Containerization**: Docker & Docker Compose

### Project Structure
```
src/
├── apps/
│   ├── users/           # User management & authentication
│   ├── tickets/         # Core ticket management
│   ├── ai_integration/  # AI service integration
│   └── csv_processor/   # CSV import/export functionality
├── ticket_system/       # Django project settings
└── manage.py
```

## 🛠️ Setup & Installation

### Prerequisites
- Docker & Docker Compose
- Python 3.11+ (if running locally)
- PostgreSQL 15+ (if running locally)
- Redis (if running locally)

### Quick Start with Docker (Recommended)

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd interview
   ```

2. **Environment Configuration**
   Create a `.env` file in the root directory:
   ```env
   # Database
   DATABASE_URL=postgresql://postgres:postgres@db:5432/ticket_management
   
   # Redis
   REDIS_URL=redis://redis:6379/0
   
   # AI Integration (Optional)
   OPENAI_API_KEY=your_openai_api_key_here
   TOGETHER_AI_API_KEY=your_together_ai_key_here
   AI_PROVIDER=openai  # or 'together'
   
   # Django
   SECRET_KEY=your-secret-key-here
   DEBUG=1
   ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0
   ```

3. **Build and Start Services**
   ```bash
   docker compose up --build
   ```

4. **Initialize Database**
   ```bash
   # Run migrations
   docker compose exec web python src/manage.py migrate
   
   # Create superuser
   docker compose exec web python src/manage.py createsuperuser
   ```

5. **Access the Application**
   - **API Base URL**: http://localhost:8000/api/
   - **API Documentation**: http://localhost:8000/api/docs/
   - **Admin Panel**: http://localhost:8000/admin/
   - **ReDoc Documentation**: http://localhost:8000/api/redoc/

### Local Development Setup

1. **Create Virtual Environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

2. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Setup Database**
   ```bash
   # Install PostgreSQL and create database
   createdb ticket_management
   
   # Run migrations
   python src/manage.py migrate
   ```

4. **Start Redis Server**
   ```bash
   redis-server
   ```

5. **Run Development Server**
   ```bash
   python src/manage.py runserver
   ```

6. **Start Celery Workers** (in separate terminals)
   ```bash
   # Worker
   celery -A ticket_system worker --loglevel=info
   
   # Beat scheduler
   celery -A ticket_system beat --loglevel=info
   ```

## 🧪 Testing

### Running Tests with Docker
```bash
# Run all tests
docker compose exec web python -m pytest

# Run specific test file
docker compose exec web python -m pytest tests/test_tickets/

# Run with coverage report
docker compose exec web python -m pytest --cov=src/apps --cov-report=html

# Run specific test class
docker compose exec web python -m pytest tests/test_tickets/test_ticket_endpoints.py::TestTicketEndpoints -v
```

### Test Configuration
- Tests are configured to use `pytest` with `pytest-django`
- Coverage threshold is set to 50% (configurable in `pytest.ini`)
- Database reuse and no-migrations flags for faster test execution
- Factory Boy and Faker for test data generation

### Test Structure
```
tests/
├── conftest.py              # Pytest fixtures
├── factories.py             # Factory Boy factories
├── test_tickets/            # Ticket-related tests
├── test_users/              # User management tests
├── test_csv_processor/      # CSV processing tests
└── test_ai_integration/     # AI integration tests
```

## 📚 API Documentation

### Authentication
The API uses JWT token authentication. First, obtain tokens by logging in:

```bash
curl -X POST http://localhost:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"username": "your_username", "password": "your_password"}'
```

Use the access token in subsequent requests:
```bash
curl -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  http://localhost:8000/api/tickets/
```

### Core Endpoints

#### Authentication (`/api/auth/`)
- `POST /api/auth/login/` - User login and token generation

#### Tickets (`/api/tickets/`)
- `GET /api/tickets/` - List tickets (filtered by user role)
- `POST /api/tickets/` - Create new ticket
- `GET /api/tickets/{id}/` - Get ticket details
- `PATCH /api/tickets/{id}/` - Update ticket
- `DELETE /api/tickets/{id}/` - Soft delete ticket
- `POST /api/tickets/ai/suggest-severity/` - Get AI severity suggestion
- `POST /api/tickets/{id}/review/` - Review ticket (Manager only)
- `GET /api/tickets/{id}/history/` - Get ticket history

#### CSV Processing (`/api/csv/`)
- `GET /api/csv/export/` - Export pending tickets to CSV
- `POST /api/csv/import/` - Import processed CSV (Manager only)
- `POST /api/csv/workflow/run/` - Run complete automated workflow (Manager only)
- `GET /api/csv/workflow/status/` - Get workflow status summary

### Filtering & Search

Tickets support advanced filtering:
```bash
# Filter by status
GET /api/tickets/?status=pending

# Filter by severity
GET /api/tickets/?severity=high

# Filter by date range
GET /api/tickets/?created_after=2024-01-01&created_before=2024-12-31

# Search in title/description
GET /api/tickets/?search=urgent

# Filter by reviewed_by
GET /api/tickets/?reviewed_by=manager_username
```

### Interactive Documentation
- **Swagger UI**: http://localhost:8000/api/docs/
- **ReDoc**: http://localhost:8000/api/redoc/
- **OpenAPI Schema**: http://localhost:8000/api/schema/

## 🤖 AI Integration

The system integrates with AI services for automatic ticket severity classification:

### Supported Providers
- **OpenAI**: GPT-3.5/GPT-4 models
- **Together AI**: Alternative provider for cost optimization

### Configuration
Set your AI provider in the environment:
```env
AI_PROVIDER=openai  # or 'together'
OPENAI_API_KEY=your_key_here
TOGETHER_AI_API_KEY=your_key_here
```

### Usage
AI suggestions are automatically generated when creating tickets, or can be requested manually:
```bash
curl -X POST http://localhost:8000/api/tickets/ai/suggest-severity/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title": "Server down", "description": "Production server is not responding"}'
```

## 📊 CSV Processing Workflow

### Export Process
1. **Manual Export**: Users can export all pending tickets via `/api/csv/export/`
2. **Automated Export**: Scheduled daily exports via Celery tasks

### Processing Simulation
The system includes a CSV processor that simulates external system processing:
- Randomly assigns status updates (Open/Closed)
- Maintains data integrity with validation

### Import Process
1. **File Upload**: Managers can upload processed CSV files
2. **Validation**: System validates ticket IDs and status values
3. **Bulk Update**: Updates ticket statuses in database
4. **Audit Trail**: Creates history entries for all changes

### Complete Workflow
Run the full automated workflow:
```bash
curl -X POST http://localhost:8000/api/csv/workflow/run/ \
  -H "Authorization: Bearer MANAGER_TOKEN"
```

## 🔧 Configuration

### Environment Variables
```env
# Django Settings
SECRET_KEY=your-secret-key
DEBUG=True/False
ALLOWED_HOSTS=localhost,127.0.0.1

# Database
DATABASE_URL=postgresql://user:pass@host:port/dbname
DB_NAME=ticket_management
DB_USER=postgres
DB_PASSWORD=postgres
DB_HOST=localhost
DB_PORT=5432

# Redis/Celery
REDIS_URL=redis://localhost:6379/0

# AI Integration
OPENAI_API_KEY=your_openai_key
TOGETHER_AI_API_KEY=your_together_key
AI_PROVIDER=openai

# Email (Production)
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=your_email
EMAIL_HOST_PASSWORD=your_password
```

### Settings Files
- `base.py` - Common settings
- `development.py` - Development-specific settings
- `production.py` - Production-specific settings  
- `test.py` - Test environment settings

## 🚀 Deployment

### Production Deployment
1. **Set Environment Variables**
   ```env
   DEBUG=False
   SECRET_KEY=your-production-secret-key
   DATABASE_URL=your-production-db-url
   ALLOWED_HOSTS=your-domain.com
   ```

2. **Use Production Settings**
   ```bash
   export DJANGO_SETTINGS_MODULE=ticket_system.settings.production
   ```

3. **Collect Static Files**
   ```bash
   python src/manage.py collectstatic --noinput
   ```

4. **Security Considerations**
   - Use environment variables for sensitive data
   - Enable HTTPS in production
   - Configure proper CORS settings
   - Set up monitoring and logging
   - Use a reverse proxy (nginx/Apache)

### Docker Production
```yaml
# docker-compose.prod.yml
version: '3.8'
services:
  web:
    build: .
    command: gunicorn ticket_system.wsgi:application --bind 0.0.0.0:8000
    environment:
      - DJANGO_SETTINGS_MODULE=ticket_system.settings.production
```

## 🔍 Monitoring & Logging

### Application Logs
Logs are stored in `src/logs/` directory with different levels:
- `django.log` - Application logs
- `celery.log` - Task execution logs
- `error.log` - Error-specific logs

### Health Checks
- Database connectivity checks
- Redis connectivity checks  
- Celery worker health monitoring

### Metrics
- Ticket creation/resolution rates
- API response times
- Task processing statistics
- User activity metrics

## 🤝 Contributing

### Development Guidelines
1. **Code Style**: Follow PEP 8 and Django best practices
2. **Testing**: Maintain test coverage above 50%
3. **Documentation**: Update API docs for new endpoints
4. **Git Workflow**: Use feature branches and pull requests

### Running Quality Checks
```bash
# Run tests with coverage
docker compose exec web python -m pytest --cov=src/apps

# Check code style (if flake8 is installed)
flake8 src/

# Run type checking (if mypy is installed)
mypy src/
```

## 📝 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 📞 Support

For support and questions:
- Create an issue in the repository
- Check the API documentation at `/api/docs/`
- Review the test cases for usage examples

## 🔄 Version History

### v1.0.0
- Initial release
- Core ticket management functionality
- AI integration for severity suggestions
- CSV import/export capabilities
- Role-based access control
- Comprehensive test suite
- Docker containerization
- API documentation 