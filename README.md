[![Review Assignment Due Date](https://classroom.github.com/assets/deadline-readme-button-22041afd0340ce965d47ae6ef1cefeee28c7c493a6346c4f15d667ab976d596c.svg)](https://classroom.github.com/a/F1hjDb63)

# UVA Intramural Sports CIO Management System

A web application built for CS 3240 (Software Engineering) at the University of Virginia. The app serves as a CIO Management System tailored to intramural sports organizations, giving teams, captains, and league officers a single place to manage rosters, schedules, standings, communications, and documents.

---

## Team

**CS 3240 — Spring 2026 | Project B-03**

- Tyler Nguyen
- Jason Lin
- Dannon Andrade
- Ngoc Lam
- Saraa Kumar

---

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3 |
| Framework | Django |
| Database | PostgreSQL (Heroku) / SQLite (local) |
| Cloud Storage | Amazon S3 |
| Hosting | Heroku |
| CI | GitHub Actions |
| Authentication | Google OAuth2 (via `django-allauth`) |

---

## User Roles

| Role | Description |
|---|---|
| **Basic User** | Can browse leagues, request to join teams, view their schedule and standings, and chat in their team group chats. |
| **Officer** | All basic user permissions, plus: create/manage leagues and teams, schedule games, record scores, upload documents, send direct messages, approve/deny join requests, manage rosters, and transfer captaincy. |
| **User Administrator** | Can only view users and change their role between Basic and Officer. Cannot access any other app features or maintain a profile. Must be created via Django admin or direct database access. |

---

## Features

### Leagues & Teams
- Browse all leagues, filterable by gender, day of week, and game time
- Create and manage leagues (officers only)
- Create teams within a league, with optional logo upload (S3-backed) and public/private setting
- One membership per user per league enforced at the model level
- Team join requests with officer approve/deny workflow
- Captain can kick members or transfer captaincy

### Game Scheduling & Standings
- Officers can schedule games between teams within the same league
- Edit or delete scheduled games; record final scores
- My Schedule view: upcoming games for all of a user's teams
- Master Schedule: officer view of all games across all leagues
- Per-league standings derived from game results (with manual win/loss/tie adjustment)

### Messaging
- Automatic group chat per team — all members can participate
- Officers can start one-on-one direct messages with any user
- Basic users can only access their team group chats

### Document Management (Bulletins)
- Officers can upload files (rules, waivers, safety procedures, etc.) stored on Amazon S3
- All users can view and download uploaded documents
- Officers can delete documents

### User Profiles
- Profile picture (S3-backed), display name, and bio
- Automatically created on first login
- Editable by the account owner

### User Administration
- Dedicated User Admin dashboard (separate login flow, no access to main app)
- View all users and their current roles
- Promote/demote between Basic and Officer; cannot assign or remove the Admin role

---

## Local Setup

```bash
# 1. Clone the repo
git clone https://github.com/<org>/project-b-03.git
cd project-b-03

# 2. Create and activate a virtual environment
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Copy and configure environment variables
cp .env.example .env
# Fill in: SECRET_KEY, GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET,
#          AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_STORAGE_BUCKET_NAME

# 5. Apply migrations
python manage.py migrate

# 6. Create a superuser (for Django admin / User Admin creation)
python manage.py createsuperuser

# 7. Run the dev server
python manage.py runserver
```

SQLite is used by default for local development. Set `DATABASE_URL` in `.env` to point to a PostgreSQL instance if preferred.

---

## Deployment (Heroku)

The app is deployed to Heroku with PostgreSQL and S3 configured via environment variables. GitHub Actions runs the test suite on every push to `main` before deployment.

Required Heroku config vars:
- `SECRET_KEY`
- `DATABASE_URL` (set automatically by the Heroku PostgreSQL add-on)
- `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET`
- `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` / `AWS_STORAGE_BUCKET_NAME` / `AWS_S3_REGION_NAME`

---

## Project Structure

```
project-b-03/
├── core/
│   ├── models.py        # UserProfile, League, Team, TeamMembership, Game, Conversation, Message, UploadedFile
│   ├── views.py         # All view logic
│   ├── forms.py         # Django forms
│   ├── urls.py          # URL routing
│   ├── admin.py         # Django admin registration
│   └── templates/       # Django HTML templates
├── project/
│   ├── settings.py
│   └── urls.py
├── requirements.txt
└── manage.py
```
