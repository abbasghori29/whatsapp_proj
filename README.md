# WhatsApp CRM System

A comprehensive, multi-tenant WhatsApp CRM system with AI-powered document management, real-time chat capabilities, knowledge base integration, and automated customer support. Built with FastAPI, React, and modern AI technologies.

## 🚀 **Key Features**

### **🏢 Multi-Tenant Architecture**
- **Complete Tenant Isolation** - Separate databases, Pinecone indexes, and configurations per tenant
- **Department Management** - Organize teams by WhatsApp Business Account (WABA)
- **Tenant Secret Codes** - Secure authentication system for multi-tenant deployments
- **Scalable Design** - Deploy on multiple servers with automatic role seeding

### **💬 Real-Time Communication**
- **WebSocket Chat** - Real-time messaging with instant updates
- **Live Inbox Updates** - New conversations and messages appear instantly
- **Agent Activity Tracking** - See who's viewing/joining conversations in real-time
- **Assignment Broadcasting** - Instant updates when agents join/leave conversations
- **Auto-Reconnect** - Robust WebSocket connections with keepalive pings

### **🤖 AI-Powered Customer Support**
- **Multi-LLM Support** - OpenAI GPT and Google Gemini integration
- **Context-Aware Responses** - Uses last 5 conversation exchanges for context
- **Knowledge Base Integration** - RAG (Retrieval-Augmented Generation) with Pinecone
- **Document Processing** - PDF, Word, Excel, and image support
- **Tenant-Specific AI Configs** - Each tenant can use different AI providers

### **📱 WhatsApp Business Integration**
- **Webhook Processing** - Automatic message reception and processing
- **Media Handling** - Support for images, documents, and attachments
- **Phone Number Status** - Check connectivity and health of WhatsApp numbers
- **Duplicate Prevention** - WhatsApp message ID tracking prevents duplicate processing
- **Multi-Platform Ready** - Extensible for Instagram, Telegram, and Facebook

### **🔐 Security & Authentication**
- **OTP Verification** - Email-based verification before tenant creation
- **Role-Based Access Control** - 5 predefined roles with granular permissions
- **Automatic Role Seeding** - Roles created automatically on app startup
- **API Key Encryption** - Secure storage of sensitive credentials
- **JWT Authentication** - Stateless authentication for API access

## 🏗️ **System Architecture**

### **Backend Stack**
- **FastAPI** - Modern, fast Python web framework
- **SQLAlchemy 2.0** - Advanced ORM with async support
- **PostgreSQL** - Primary database with JSON support
- **Redis** - Caching, session management, and Celery broker
- **Pinecone** - Vector database for AI knowledge base
- **Alembic** - Database migrations with environment-based config
- **Celery** - Background task processing and scheduling

### **AI & ML Stack**
- **LangChain** - LLM framework and document processing
- **OpenAI GPT** - GPT-3.5-turbo and GPT-4 integration
- **Google Gemini** - Alternative LLM provider
- **Pinecone** - Vector similarity search and storage
- **Text Processing** - PyPDF, unstructured, and custom chunking

### **Real-Time Stack**
- **WebSockets** - FastAPI WebSocket support
- **Connection Management** - Robust connection tracking and broadcasting
- **Event Broadcasting** - Real-time inbox and chat updates
- **Keepalive System** - Automatic connection maintenance

## 📁 **Project Structure**

```
whatsapp_crm/
├── backend/
│   ├── config/
│   │   ├── settings.py              # Environment-based configuration
│   │   └── celery_config.py         # Background task configuration
│   ├── core/
│   │   └── database.py              # Database connection and models
│   ├── models/                      # SQLAlchemy database models
│   │   ├── ai_config.py             # AI provider configurations
│   │   ├── attachment.py            # File attachment management
│   │   ├── conversation.py          # Chat conversations and messages
│   │   ├── email_otp.py             # OTP verification system
│   │   ├── integration.py           # Platform integrations
│   │   ├── knowledge_base.py        # Document and vector management
│   │   ├── patient.py               # Customer information
│   │   ├── permission.py            # Role-based access control
│   │   ├── tenant.py                # Multi-tenant management
│   │   ├── user.py                  # User and agent management
│   │   └── vector_db_config.py      # Pinecone configuration
│   ├── routers/                     # API endpoints and WebSocket handlers
│   │   ├── ai.py                    # AI response generation
│   │   ├── ai_config.py             # AI provider management
│   │   ├── attachments.py           # File upload and management
│   │   ├── auth.py                  # OTP authentication
│   │   ├── chat.py                  # Real-time chat and WebSocket management
│   │   ├── conversation.py          # Conversation management
│   │   ├── department.py            # Department organization
│   │   ├── inbox.py                 # Inbox listing and filtering
│   │   ├── knowledge_base.py        # Document CRUD operations
│   │   ├── permission.py            # Permission management
│   │   ├── platform_config.py       # Platform integration setup
│   │   ├── role.py                  # Role management and seeding
│   │   ├── tenant.py                # Tenant creation and management
│   │   ├── user.py                  # User registration and authentication
│   │   ├── vector_db_config.py      # Pinecone setup
│   │   └── webhook.py               # Platform webhook processing
│   ├── services/                    # Business logic and external integrations
│   │   ├── ai_config_service.py     # AI configuration management
│   │   ├── ai_gemini.py             # Google Gemini integration
│   │   ├── ai_openai.py             # OpenAI integration
│   │   ├── attachment_service.py    # File processing and management
│   │   ├── auth_service.py          # Authentication logic
│   │   ├── encryption_service.py    # API key encryption
│   │   ├── file_processing_service.py # Document text extraction
│   │   ├── media_upload_service.py  # WhatsApp media upload
│   │   ├── otp_service.py           # OTP generation and verification
│   │   ├── platform_factory.py      # Dynamic platform service creation
│   │   ├── redis_service.py         # Redis operations
│   │   ├── role_seeding_service.py  # Automatic role creation
│   │   └── vector_db.py             # Pinecone operations
│   ├── integrations/                # Platform-specific integrations
│   │   ├── base/
│   │   │   └── messaging_service.py # Base messaging interface
│   │   └── whatsapp/
│   │       └── whatsapp_service.py  # WhatsApp Business API integration
│   ├── tasks/                       # Celery background tasks
│   │   └── attachment_tasks.py      # Automatic file cleanup
│   ├── migrations/                  # Database schema migrations
│   ├── scripts/                     # Startup and maintenance scripts
│   │   ├── start_celery.bat         # Windows Celery startup
│   │   └── start_celery.sh          # Linux/Mac Celery startup
│   ├── main.py                      # FastAPI application entry point
│   └── requirements.txt             # Python dependencies
```

## 🚀 **Quick Start**

### **Prerequisites**
- **Python 3.8+** with pip
- **PostgreSQL 12+** database
- **Redis 6+** for caching and Celery
- **Pinecone account** for vector database
- **WhatsApp Business API** access
- **Email service** for OTP verification

### **Environment Setup**

Create a `.env` file in the backend directory:

```env
# Database Configuration
DATABASE_URL=postgresql://username:password@localhost:5432/whatsapp_crm
DB_HOST=localhost
DB_PORT=5432
DB_NAME=whatsapp_crm
DB_USER=username
DB_PASSWORD=password

# Redis Configuration
REDIS_URL=redis://localhost:6379/0
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0

# JWT Configuration
JWT_SECRET_KEY=your-secret-key-here
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30

# Email Configuration for OTP
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
EMAIL_ADDRESS=your-email@gmail.com
EMAIL_PASSWORD=your-app-password

# Security
SECRET_KEY=your-secret-key-for-encryption

# Cache Configuration
CACHE_TTL=3600
CACHE_KEY_PREFIX=whatsapp_crm:
```

### **Installation & Setup**

1. **Clone and Setup**
```bash
git clone <repository-url>
cd whatsapp_crm/backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

2. **Database Setup**
```bash
# Run migrations (automatically uses .env DATABASE_URL)
alembic upgrade head
```

### **🗄️ Database Migration Setup (Alembic)**

**Note:** The `migrations/` folder is intentionally excluded from this repository (gitignored) to allow clients to set up their own migration history and avoid conflicts between different deployments.

Since the migrations folder is not included in the repository, clients need to set up Alembic from scratch. Here's the complete setup process:

#### **Step 1: Initialize Alembic**
```bash
cd backend
alembic init migrations
```

#### **Step 2: Configure Alembic**
Replace the generated `migrations/env.py` with this configuration:

```python
from logging.config import fileConfig
from sqlalchemy import engine_from_config
from sqlalchemy import pool
from alembic import context
from config.settings import settings
from core.database import Base
import models

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Set the sqlalchemy.url in the alembic.ini file
config.set_main_option("sqlalchemy.url", settings.database_url)

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
target_metadata = Base.metadata

def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
```

#### **Step 3: Create Initial Migration**
```bash
# Generate the initial migration from your current models
alembic revision --autogenerate -m "Initial database schema"

# This will create a migration file in migrations/versions/
# Review the generated migration file before applying
```

#### **Step 4: Apply Migration**
```bash
# Apply the migration to create all tables
alembic upgrade head
```

#### **Step 6: Verify Setup**
```bash
# Check current migration status
alembic current

# View migration history
alembic history

# Check if database is up to date
alembic check
```


#### **Important Notes:**
- **Always review** generated migrations before applying
- **Backup your database** before running migrations in production
- **Test migrations** in a development environment first
- **Environment variables** in `.env` will override `alembic.ini` settings
- **Models must be imported** in `env.py` for autogenerate to work

#### **Why This Approach?**
This gitignore approach for migrations provides several benefits:

✅ **No Migration Conflicts** - Each client has their own migration history
✅ **Clean Repository** - No migration files cluttering the codebase
✅ **Flexible Deployment** - Clients can start from any database state
✅ **Independent Evolution** - Each deployment can evolve independently
✅ **Easy Setup** - Clear, step-by-step setup process for new clients

#### **Migration Workflow for Clients:**
1. **Initial Setup** - Follow the steps above to create first migration
2. **Development** - Use `alembic revision --autogenerate` for schema changes
3. **Production** - Always review and test migrations before applying
4. **Rollbacks** - Use `alembic downgrade` if needed (be careful with data)


3. **Start Background Services**
```bash
# Start Redis
redis-server

# Start Celery (Windows)
scripts/start_celery.bat

# Start Celery (Linux/Mac)
scripts/start_celery.sh
```

4. **Launch Application**
```bash
python main.py
# Or with uvicorn:
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

## 📚 **API Documentation**

### **🔐 Authentication & Setup**

#### **OTP Verification (Required First)**
- `POST /api/auth/send-otp` - Send OTP to email
- `POST /api/auth/verify-otp` - Verify OTP before tenant creation

#### **Tenant Management**
- `POST /api/tenant/` - Create new tenant (after OTP verification)
- `GET /api/tenant/` - List all tenants
- `GET /api/tenant/{tenant_id}/secret-code` - Get tenant secret code
- `POST /api/tenant/{tenant_id}/regenerate-secret-code` - Regenerate secret code

#### **User Registration & Authentication**
- `POST /api/user/signup` - Create user with tenant secret code
- `POST /api/user/login` - User login with tenant authentication
- `GET /api/user/` - List users for tenant
- `GET /api/user/{user_id}` - Get user details
- `PUT /api/user/{user_id}` - Update user
- `DELETE /api/user/{user_id}` - Delete user

### **🤖 AI Configuration**

#### **LLM Setup**
- `POST /api/ai-config/llm` - Create LLM configuration (OpenAI/Gemini)
- `GET /api/ai-config/llm` - List LLM configurations
- `PUT /api/ai-config/llm/{config_id}/enable` - Enable LLM config
- `DELETE /api/ai-config/llm/{config_id}` - Delete LLM config

#### **Embedding Setup**
- `POST /api/ai-config/embedding` - Create embedding configuration
- `GET /api/ai-config/embedding` - List embedding configurations
- `PUT /api/ai-config/embedding/{config_id}/enable` - Enable embedding config
- `DELETE /api/ai-config/embedding/{config_id}` - Delete embedding config

#### **AI Response Generation**
- `POST /api/ai/bot-response` - Get AI response with knowledge base context

### **📱 Platform Integration**

#### **WhatsApp Setup**
- `POST /api/platform-config` - Configure WhatsApp Business API
- `GET /api/platform-config/whatsapp` - Get WhatsApp configuration
- `PUT /api/platform-config` - Update platform configuration
- `DELETE /api/platform-config/whatsapp` - Delete configuration

#### **Phone Number Status**
- `GET /api/phone-numbers/status` - Check WhatsApp phone number connectivity
- `GET /api/platforms/supported` - List supported platforms

### **📚 Knowledge Base Management**

#### **Document Upload & Processing**
- `POST /api/knowledge-base/upload` - Upload document (PDF, Word, Excel, images)
- `GET /api/knowledge-base/` - List documents with pagination
- `GET /api/knowledge-base/{document_id}` - Get document details
- `PUT /api/knowledge-base/{document_id}` - Update document (enable/disable)
- `DELETE /api/knowledge-base/{document_id}` - Delete document
- `DELETE /api/knowledge-base/tenant/{tenant_id}/reset` - Reset tenant knowledge base

#### **Vector Database Configuration**
- `POST /api/vector-db-config` - Configure Pinecone connection
- `GET /api/vector-db-config` - Get Pinecone configuration
- `PUT /api/vector-db-config` - Update Pinecone settings

### **💬 Real-Time Chat & Inbox**

#### **WebSocket Endpoints**
- `ws://.../api/inbox/ws?tenant_id=X&department_id=Y` - Real-time inbox updates
- `ws://.../api/chat/{conversation_id}/ws` - Real-time conversation chat

#### **Chat Operations**
- `POST /api/chat/send-message` - Send text message via WhatsApp
- `POST /api/chat/send-attachment` - Send file attachment via WhatsApp
- `GET /api/chat/conversations/{tenant_id}` - Get conversations
- `GET /api/chat/conversation/{conversation_id}` - Get conversation with messages

#### **Conversation Management**
- `POST /api/conversations/{conversation_id}/join`