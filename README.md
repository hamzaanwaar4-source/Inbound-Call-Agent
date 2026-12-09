# Inbound Call Agent (`marco_project`)

Django REST Framework backend for the Inbound Call Agent platform, integrating OpenAI, LangChain, JWT authentication, email notifications, and Google Cloud Storage.

## Project Structure

```
Inbound-Call-Agent/
└── marco_project/
    ├── core/             # Core models, views, serializers, feedback generator, mail utils
    ├── marco_project/    # Django settings, URLs, WSGI/ASGI
    ├── manage.py
    └── requirements.txt
```

## Quick Start

### 1. Install Dependencies

```bash
cd marco_project
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp ../.env.example .env
```

Update `.env` with your database, OpenAI, email, and Google Cloud Storage credentials.

### 3. Run Migrations & Server

```bash
python3 manage.py migrate
python3 manage.py runserver
```
