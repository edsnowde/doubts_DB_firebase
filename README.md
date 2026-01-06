# Doubt/Q&A Backend (FastAPI + Firestore)

Project: Backend for doubt/question sessions where users post doubts and admins answer and moderate. Uses Firestore as the primary storage.

## Aim
- Allow users to post doubts (private to admins initially).
- Admins view, reply, and choose to make a doubt+answer public or keep private.
- Store data in Firebase Firestore using a structured `doubts` collection.

## Key features
- User endpoints to create and list own doubts.
- Admin endpoints to list, reply, moderate, assign, resolve, and close doubts.
- Priority auto-assignment and urgent notifications (placeholder hooks).
- Firestore-backed storage with clear document schema.

## Data model (Firestore)
Collection: `doubts`
Each document fields (recommended names & types):
- `doubt_id` (string) — document id
- `user_uid` (string)
- `user_info` (map) — `{ name, email }`
- `question_title` (string)
- `question_content` (string)
- `category` (string)
- `subcategory` (string | null)
- `related_item_id` (string | null)
- `related_item_type` (string | null) — `course` or `webinar`
- `chapter_id`, `lesson_id` (string | null)
- `has_attachment` (bool)
- `attachment_urls` (array of strings)
- `status` (string) — `pending`, `answered`, `hidden`, `resolved`, `closed`
- `responses` (array of maps) — each response contains `response_id`, `admin_uid`, `admin_name`, `response_text`, `response_type`, `created_at`, `updated_at`, `helpful_votes`, `unhelpful_votes`
- `assignment` (map) — `{ assigned_to, assigned_by, assigned_at, priority: { level, reasons, auto_assigned, admin_assigned }, estimated_response_time, tags }
- `is_resolved`, `is_closed`, `is_urgent` (bool)
- `views_count`, `helpful_votes`, `unhelpful_votes` (number)
- `created_at`, `updated_at`, `first_response_at`, `resolved_at`, `closed_at` (timestamps)

Example document (JSON):
{
  "user_uid": "uid_123",
  "user_info": { "name": "Alice", "email": "alice@example.com" },
  "question_title": "Unable to access chapter 3",
  "question_content": "I get a 403 when accessing chapter 3 videos...",
  "category": "technical",
  "status": "pending",
  "is_urgent": false,
  "assignment": { "assigned_to": null, "priority": { "level": "medium", "reasons": [], "auto_assigned": true } },
  "responses": [],
  "created_at": "2025-12-31T12:00:00Z"
}

## Firestore layout & indexes
- Primary collection: `doubts`
- Subcollection (optional) for response votes: `doubts/{doubt_id}/response_votes`
- Recommended indexes:
  - `user_uid` (for listing user doubts)
  - `assignment.assigned_to` + `status` (for admin queues)
  - `created_at` (for sorting/pagination)

## API Endpoints (map to router)
- `POST /doubts/` — Create a doubt (user)
- `GET /doubts/` — List user's doubts
- `GET /doubts/all` — List all doubts (admin)
- `PUT /doubts/{doubt_id}/reply` — Reply to doubt (admin)
- `PUT /doubts/{doubt_id}/moderate` — Moderate (make public/private, change status)
- Additional endpoints to implement:
  - `PUT /doubts/{doubt_id}/assign` — assign to admin
  - `POST /doubts/{doubt_id}/vote` — vote on response helpfulness
  - `GET /doubts/search` — search/filter

## Auth & Roles
- Use Firebase Authentication tokens for auth.
- Two roles: `user` and `admin`.
- Protect admin routes using dependency that verifies `admin` claim or specific UID list.

## Security (Firestore rules) — high level
- Users may `create` and `read` their own doubts.
- Admins may `read` and `write` all doubts.
- Public doubts (status = `answered` and not `hidden`) may be readable by all authenticated users.

Example (pseudocode):
- allow create: if request.auth != null and request.resource.data.user_uid == request.auth.uid
- allow read: if resource.data.status == 'answered' && !resource.data.hidden OR resource.data.user_uid == request.auth.uid OR request.auth.token.admin == true
- allow update/delete: only for admins or the original user for limited fields

## Setup & Quick start
Prerequisites: Python 3.10+, Firebase project, service account JSON if running server-side.

1. Create virtualenv and install deps
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

2. Set environment variables
- `GOOGLE_APPLICATION_CREDENTIALS` -> path to service account JSON
- `FIRESTORE_EMULATOR_HOST` -> optional when using emulator

3. Run server (development)
```bash
uvicorn app.main:app --reload --port 8000
```

## Example requests
Create doubt (user):
```bash
curl -X POST http://localhost:8000/doubts/ \
  -H "Authorization: Bearer <ID_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"question_title":"Issue with video playback","question_content":"Video stalls at 00:30...","related_item_id":"course_123"}'
```
Admin reply (admin):
```bash
curl -X PUT http://localhost:8000/doubts/{doubt_id}/reply \
  -H "Authorization: Bearer <ADMIN_ID_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"response_text":"Please clear your cache and try again.", "make_public": true}'
```

## Next steps (planned)
- Add `requirements.txt` and scaffold `app/` structure.
- Implement `app/core/firebase.py` to expose `db` and helper functions.
- Implement auth dependencies that verify Firebase ID tokens and admin claims.
- Wire the Pydantic models into the route handlers and persist to Firestore.
- Add tests and CI.

## Notes
- The provided Pydantic models use `datetime` heavily — when writing to Firestore convert to ISO strings or Firestore `Timestamp` objects.
- The current model code uses async signatures; `google-cloud-firestore` client is synchronous. Choose either an async wrapper (e.g., run sync calls in threadpool) or adapt model methods to sync.

## Implemented updates (what I did)

- Added and deployed `firestore.rules` (now enforces authenticated creates and owner/admin updates).
- Added `firestore.indexes.json` containing a composite index for `doubts` (related_item_id + created_at).
- Updated `firebase.json` with emulator config and deploy targets (rules & indexes).
- Added `scripts/cloud_write.py` to perform a direct cloud-write using the repo `service-account.json` for verification.
- Implemented Firestore initialization improvements in `app/core/firebase.py` to prefer `service-account.json` when available and log initialization steps.
- Created and tested both emulator and cloud workflows; confirmed cloud writes succeed using `scripts/cloud_write.py`.
 - Implemented moderation helpers (`hide_doubt`, `unhide_doubt`, `set_status`) in `app/models/doubt.py` and wired them into the `moderate` route (`PUT /doubts/{doubt_id}/moderate`).
 - Added test scripts: `scripts/mod_flow.py` (creates a doubt, hides it, unhides it) and `scripts/get_doc.py` (reads a document from cloud Firestore). The moderation flow was executed successfully during testing — sample doc id created: `4ITbNJSsxyMXl8zgDdap` (status restored after unhide).

## Files added/changed

- `firebase.json` — emulator config and deploy targets
- `firestore.rules` — stricter rules for `doubts`
- `firestore.indexes.json` — minimal index
- `scripts/cloud_write.py` — helper to write a test doc to cloud Firestore
- `app/core/firebase.py` — initialization logging & project detection
- `app/models/doubt.py` & `app/routes/doubt_routes.py` — business logic and routes (existing files updated earlier)

## How to run (emulator workflow)

1) Install Firebase CLI:

```powershell
npm install -g firebase-tools
```

2) Initialize emulators (you already ran this once):

```powershell
firebase init emulators
```

3) Start Firestore emulator (detached window recommended on Windows):

```powershell
Start-Process -FilePath cmd.exe -ArgumentList '/c start "FirestoreEmulator" firebase emulators:start --only firestore' -WorkingDirectory 'C:\Users\syedf\Desktop\GitHub\florix'
```

4) Verify port and UI:

```powershell
Test-NetConnection -ComputerName 127.0.0.1 -Port 8080
# Emulator UI: http://127.0.0.1:4000/firestore
curl "http://127.0.0.1:8080/v1/projects/florix-812d5/databases/(default)/documents/doubts"
```

5) Run backend pointing to emulator (same shell):

```powershell
$env:FIRESTORE_EMULATOR_HOST="127.0.0.1:8080"
$env:GOOGLE_CLOUD_PROJECT="florix-812d5"
uvicorn app.main:app --reload
```

6) Test POST to app (emulator):

```bash
curl -X POST "http://127.0.0.1:8000/doubts/" \
  -H "Content-Type: application/json" \
  -d '{"question_title":"Test: emulator POST","question_content":"Emulator write test","related_item_id":"emul_test","related_item_type":"test","is_urgent":false}'
```

## How to run (cloud workflow)

1) Ensure your `service-account.json` (with Firestore permissions) is available in repo root or set `GOOGLE_APPLICATION_CREDENTIALS` to its path.

2) Deploy rules & indexes to your cloud project (already executed from this repo):

```powershell
Remove-Item Env:\FIRESTORE_EMULATOR_HOST -ErrorAction SilentlyContinue
firebase deploy --only firestore --project florix-812d5
```

3) Start backend pointing to cloud Firestore:

```powershell
Remove-Item Env:\FIRESTORE_EMULATOR_HOST -ErrorAction SilentlyContinue
$env:GOOGLE_APPLICATION_CREDENTIALS="C:\Users\syedf\Desktop\GitHub\florix\service-account.json"
$env:GOOGLE_CLOUD_PROJECT="florix-812d5"
uvicorn app.main:app --reload
```

4) Test POST (cloud write):

```bash
curl -X POST "http://127.0.0.1:8000/doubts/" \
  -H "Content-Type: application/json" \
  -d '{"question_title":"Test: cloud POST","question_content":"This is a test to confirm cloud write","related_item_id":"cloud_manual","related_item_type":"test","is_urgent":false}'
```

5) Verify in Firestore Console:

Open: https://console.firebase.google.com/u/0/project/florix-812d5/firestore/databases/-default-/data and inspect the `doubts` collection.

## Quick verification & helper commands

- Direct cloud write helper:

```powershell
python scripts\cloud_write.py  # prints WROTE <doc-id> on success
```

- Moderation test helper (create -> hide -> unhide -> show):

```powershell
$env:PYTHONPATH="."; python scripts\mod_flow.py
# or directly read a document by id:
python scripts\get_doc.py <doc-id>
```

- Export emulator data (if you need a snapshot):

```bash
firebase emulators:export ./emulator-data
```

## Notes & recommendations

- `firestore.rules` is stricter now — review `isAdmin()` and adjust claim names to match your auth system.
- Ensure the emulator is stopped and `FIRESTORE_EMULATOR_HOST` is not set when you want cloud writes.
- If you see `PermissionDenied` for cloud writes, grant `roles/firestore.admin` (or appropriate Firestore roles) to your service account in GCP IAM.
- Consider committing `firestore.rules` and `firestore.indexes.json` to source control (already in repo).

---

If you'd like, I can commit these README changes to git and push, then run a live POST through the running backend and show the exact document in the Cloud Console. Let me know which to do next.