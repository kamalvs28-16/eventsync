# EventSync - Live Workshop Check-In

Real-time Flask app for workshop attendance. Participants get short-lived
check-in codes, volunteers check them in at a kiosk, organizers watch live
counts. No personal data is stored (synthetic usernames only).

## Setup (clean environment, Windows PowerShell)
```powershell
python -m venv venv
venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env        # then edit .env (SECRET_KEY, SEED_PASSWORD)
python -m flask --app wsgi db upgrade
python seed.py
python -m flask --app wsgi run --debug
python -m pytest -v
```
Generate a key: `python -c "import secrets; print(secrets.token_hex(32))"`

## Demo users (password = SEED_PASSWORD in .env)
organizer1, checker1, checker2, participant1 ... participant8

## Core rules
- Code TTL set by CODE_TTL_SECONDS (default 180). Only a keyed hash is stored.
- One check-in per participant per session (UNIQUE constraint + atomic claim).
- Repeat scan returns the original success; count never changes.
- Sessions block check-ins when full.
- Roles enforced on the server with @role_required.
- Dashboard updates over SSE, with last-updated time and a stale banner.

## Structure
app/models.py, app/auth.py, app/services/checkin_service.py,
app/routes/*, app/templates/*, tests/*, seed.py

## AI assistance disclosure
Parts of this project were built with help from an AI assistant (Claude).
All code was reviewed, tested and can be explained by the author.