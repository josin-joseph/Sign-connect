# Sign Connect

Sign Connect includes the Module 1 account and accessibility foundation, the Module 2 meeting foundation, and a standalone Module 3 camera and hand-landmark prototype. People can register, sign in, manage their profile and preferences, create a meeting, share a join link, and join an SFU-backed audio/video room. Django authorizes meetings and signs short-lived LiveKit tokens; LiveKit carries the media. Module 3 runs as a separate local Python application and does not process or record the LiveKit camera stream.

## Included in this release

- Email-based registration and JWT sign-in, refresh, and sign-out.
- Protected profile and Malayalam/English, ISL, and voice preferences.
- Authenticated meeting creation, shareable links, join authorization, short-lived LiveKit tokens, host-only meeting end, leave tracking, and meeting history.
- Pre-join device selection and name, participant video layout, microphone/camera controls, screen sharing, ephemeral room chat, and leave controls.
- Responsive meeting-style layout, keyboard focus, form feedback, and reduced-motion support.
- Standalone local webcam preview with MediaPipe Tasks hand landmarks, handedness, normalization, a bounded sequence buffer, and JSON output. Module 4 adds a static image-to-landmark extraction path, classifier training, and an independent inference API; its downloaded character datasets still need license/label review and a separate signer-held-out test set.

Pose detection, connection between the local AI prototype and a LiveKit meeting, calendar scheduling, persistent chat, recording, captions, full dynamic sign recognition, and live translation are not implemented in this MVP. Module 4 has a preliminary static-sign baseline trained with a random image split; its results do not establish performance on unseen signers. Room chat is provided by the LiveKit component and is not stored by Sign Connect.

## Prerequisites

- Python 3.11 or newer.
- Node.js 20.19+ (Vite 8 requirement).
- PostgreSQL 15+ and a local database role.
- A browser that supports WebRTC, camera/microphone access, and screen sharing.

For a quick local demo without PostgreSQL credentials, set `DB_ENGINE=sqlite` in the backend `.env`. The default remains PostgreSQL; SQLite is intended for a single-machine development run.

LiveKit Cloud or a self-hosted LiveKit server is required for meeting media. The backend uses an in-memory Channels layer in development; Redis is not required until Django Channels application events are enabled. Production must use HTTPS and configure a supported TURN path for calls across restrictive networks. Camera and microphone access require localhost or HTTPS.

## Backend setup

From the repository root in PowerShell:

```powershell
cd services/backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Create a PostgreSQL database and a least-privilege application role. Then fill in `services/backend/.env`, including a fresh secret key. For example, generate one with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

Set `SECRET_KEY` to the generated value and fill in `DB_NAME`, `DB_USER`, and `DB_PASSWORD`. Keep `.env` private.

For a local PostgreSQL instance, an administrator can create the application role and database with:

```sql
CREATE USER isl_connect_user WITH PASSWORD 'use-a-unique-strong-password';
CREATE DATABASE isl_connect OWNER isl_connect_user;
```

For the first meeting demo, create a LiveKit Cloud project and put its server URL, API key, and API secret in the private `services/backend/.env` file. Self-hosted LiveKit uses the same environment variables. Keep all three values on the backend; none belongs in `apps/web/.env.local`.

The custom email user model must be active before creating the first database migration. From `services/backend`:

```powershell
python manage.py makemigrations users meetings
python manage.py migrate
python manage.py createsuperuser
daphne -b 127.0.0.1 -p 8000 config.asgi:application
```

The API is at `http://127.0.0.1:8000/api/`. Django admin is at `http://127.0.0.1:8000/admin/`.

## Web setup

In another PowerShell window:

```powershell
cd apps/web
npm ci
Copy-Item .env.example .env.local
npm run dev
```

The Vite development server is at `http://localhost:5173/`. `VITE_API_BASE_URL` and `VITE_WS_BASE_URL` are browser-visible configuration values, not secrets.

## API routes

| Method | Path | Access |
| --- | --- | --- |
| POST | `/api/auth/register/` | Public |
| POST | `/api/auth/login/` | Public |
| POST | `/api/auth/refresh/` | Refresh token |
| POST | `/api/auth/logout/` | Signed in; refresh token in body |
| GET/PATCH | `/api/auth/me/` | Signed in; current user only |
| POST | `/api/meetings/` | Signed in; create a room |
| GET | `/api/meetings/{code}/` | Signed in; fetch meeting metadata/status |
| POST | `/api/meetings/{code}/join/` | Signed in; authorize membership and mark joined |
| POST | `/api/meetings/{code}/token/` | Signed in; member only; issue room-scoped LiveKit token |
| POST | `/api/meetings/{code}/leave/` | Signed in; record participant leave time |
| POST | `/api/meetings/{code}/end/` | Host only; end the meeting |
| GET | `/api/meetings/history/` | Signed in; meetings with participant records |

## Meeting setup and production work

The browser joins LiveKit using a short-lived token scoped to an opaque internal room name. Django keeps the LiveKit API secret and does not relay media. Each room has an eight-character share code and expires four hours after creation. Participants must sign in. The host can end the room; meeting state is checked by active clients, and new join/token requests are rejected after the host ends it. The backend emits JSON audit events for the meeting lifecycle without logging participant names or tokens.

Set `LIVEKIT_URL`, `LIVEKIT_API_KEY`, and `LIVEKIT_API_SECRET` in the backend environment before joining a meeting. The frontend uses LiveKit's conference UI for participant layout, screen sharing, controls, and in-room ephemeral chat. Persistent chat, waiting-room admission, recording, calendar scheduling, captions, metrics, and ISL translation remain future work. Production also needs HTTPS/WSS, TURN, abuse controls, room cleanup, and real multi-browser/network verification. See [Module 2 analysis and implementation](docs/module-2-analysis-and-implementation.md) for the guide-to-code review and remaining decisions.

## Module 3 local camera prototype

The AI prototype uses its own webcam session. It does not tap into or share the camera feed used by a LiveKit call. It detects up to two hands, shows landmarks on the matching inference frame, emits a versioned JSON packet, and keeps a bounded in-memory feature sequence. Module 4 provides a static-sign training pipeline and separate HTTP inference service; a trained model requires a reviewed and permissioned dataset. See [the Module 4 analysis and implementation](docs/module-4-analysis-and-implementation.md) and [the AI service guide](services/ai/README.md).

From the repository root in PowerShell:

```powershell
py -3.11 -m venv services\ai\.venv
services\ai\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r services\ai\requirements.txt
Set-Location services\ai
python -m src.main
```

Download the Hand Landmarker `.task` model from the [official MediaPipe model section](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker#models) and save it as `services/ai/models/hand/hand_landmarker.task`. Model files and datasets are ignored by Git. Press `Q` or `Esc` in the preview window to exit. The default camera is device 0 at 1280×720 using the Windows DirectShow backend. Set `ISL_CAMERA_INDEX`, `ISL_FRAME_WIDTH`, `ISL_FRAME_HEIGHT`, or `ISL_CAMERA_BACKEND` to override those values (`DSHOW`, `MSMF`, or `ANY`). The packet schema and camera troubleshooting steps are documented in [the Module 3 AI README](services/ai/README.md). See [the Module 3 implementation analysis](docs/module-3-analysis-and-implementation.md) for the scope and decisions behind this prototype.

Access and refresh tokens currently live in `sessionStorage` for the prototype. This storage is readable by page JavaScript; before a public release, consider a backend-for-frontend with secure HttpOnly cookies and CSRF protection. Keep access tokens short-lived, never log credentials, and rotate any secret that is accidentally exposed.

## Configuration

Backend variables and development defaults are listed in `services/backend/.env.example`. Web variables and defaults are listed in `apps/web/.env.example`. The backend only allows the configured web origin. Production must set `DEBUG=False`, explicit `ALLOWED_HOSTS`, strong private secrets, HTTPS/WSS, LiveKit credentials, and a real TURN service. Redis is needed when Django Channels application-event consumers are enabled.
