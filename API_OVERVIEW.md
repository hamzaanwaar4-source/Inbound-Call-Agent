# API Endpoints (`core/urls.py`)

## Authentication & Users
- `POST /register/` — Register a new user
- `POST /login/` — Authenticate and obtain JWT tokens
- `GET /admin1/users/all/` — List all users (admin)
- `PUT /user/update-profile/` — Update current user profile

## Scenarios & Voices
- `GET /all-scenarios/` — List all scenarios
- `GET /get-active-scenarios/` — List active scenarios
- `GET /get-scenario/<scenario_id>/` — Get scenario details
- `POST /add-scenario/` | `PUT /update-scenario/` | `DELETE /delete-scenario/<scenario_id>/`
- `GET /all-voices/` | `POST /add-voice/`

## Conversations, Feedback & RAG
- `GET /get-token/<scenario_id>/` — Get ephemeral realtime token
- `POST /conversations/submit/` — Submit a conversation
- `GET /conversations/my/` — List current user conversations
- `POST /generate-feedback/<conversation_id>/` — Generate AI feedback
- `GET/POST /rag-files/` — Manage sales expert RAG files
- `GET/PUT /customization/` — Branding & theme customization
- `GET /api/admin/analytics/` — Admin analytics
