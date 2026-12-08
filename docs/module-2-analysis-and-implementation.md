# Sign Connect Module 2 Analysis and Implementation

## Purpose

The supplied Module 2 guide defines a multi-participant meeting product for Sign Connect, with Django handling meeting identity and authorization and LiveKit handling audio, video, and screen sharing. This is a shift from the existing peer-to-peer prototype: Django must never relay media, and a browser must receive a LiveKit token only after the API confirms that the signed-in user may join.

The guide explicitly keeps sign-language detection, gesture classification, translation, and text-to-speech out of Module 2. It reserves a later integration point for local camera-track processing without duplicating camera access.

## Requirement review

| Guide requirement | Implementation status |
| --- | --- |
| Create a meeting with a unique public code and share URL | Implemented in the meeting API and dashboard flow |
| Persist meeting identity, lifecycle, host, and participants | Implemented through meeting and participant models and a migration |
| Authorize join before issuing a room token | Implemented as separate join and token endpoints |
| Use an SFU instead of full-mesh peer connections | Frontend now connects through LiveKit; the old P2P signaling route was removed |
| Keep LiveKit API credentials on the backend | Backend-only environment settings; the browser receives a short-lived, room-scoped token |
| Pre-join device selection, preview, media toggles, and display name | Implemented with LiveKit's pre-join UI |
| Participant tiles, screen share, basic room chat, and media controls | Provided by LiveKit's conferencing component |
| Host-only meeting end | Enforced by the Django endpoint and a host-only LiveKit room-admin grant |
| Connection and device error states | LiveKit errors and the device pre-join flow show user-facing feedback; reconnect behavior is managed by the LiveKit client |
| Meeting history | Authenticated API endpoint implemented for persisted participants |
| Chat/presence foundation | Basic ephemeral chat is provided by the LiveKit room UI; stored chat and Django Channels application events remain a later enhancement |
| Basic metrics and structured logging | JSON audit events are implemented for create, join, token issue, leave, and end, with user/meeting UUIDs but no names, email addresses, or tokens. A metrics backend and dashboards remain deployment work. |
| HTTPS, TURN, production deployment, two/three-browser verification | Deployment and real-device verification remain operational setup work |

## Repository changes

- The meetings app now distinguishes an eight-character share code from an opaque internal LiveKit room name.
- Meeting records carry a title, host, status, create/start/end times, and four-hour expiry.
- Participant records retain role, authorization, chosen display name, and join/leave timestamps.
- Meeting lifecycle events are emitted as JSON logs with pseudonymous IDs and no room tokens or profile data.
- The API exposes create, detail, join, token, leave, end, and history routes. Joining and token issuance are separate so the backend checks membership and meeting status before it signs a token.
- The web app recognizes `/meet/<code>` links, validates meeting metadata, shows a device-check lobby, and enters the room only after the API returns a token.
- The old raw peer-to-peer WebSocket media signaling path has been removed from the active ASGI application. Application-event WebSockets can be added later for durable chat, lobby, or moderation events.

## Local setup still required

1. Install the backend dependencies and apply migrations from `services/backend`.
2. Create a LiveKit Cloud project (recommended for the first demo) or configure a self-hosted LiveKit server.
3. Put `LIVEKIT_URL`, `LIVEKIT_API_KEY`, and `LIVEKIT_API_SECRET` in the private backend `.env`. Never put the API key or secret in Vite variables or browser code.
4. Set `WEB_ORIGIN` to the deployed or local frontend origin so generated invite URLs point to the right application.
5. Run the backend over HTTPS/WSS outside localhost and configure TURN for production networks.
6. Verify a two-browser call, then add third-user, permission-denial, reconnection, host-end, and leave-history scenarios.

## Recommendations and open choices

- Start with LiveKit Cloud for the first working demonstration; decide on self-hosting when expected usage, privacy, network, and operating-cost needs are known.
- Keep the default four-hour meeting expiry for this prototype. A scheduled calendar, waiting room, access list, or lobby approval flow needs its own product rules.
- Decide whether meeting history should retain only the records added here or later include chat and audit events. Chat persistence has privacy and retention implications.
- Configure LiveKit room cleanup and deployment metrics before public launch. The host-end API closes access in the app and participants leave after the meeting status is refreshed; deployment-side room cleanup is still needed for a strict immediate server-side disconnect guarantee.

## Scope exclusions

The guide does not ask Module 2 to implement ISL recognition, translation, captions, text-to-speech, recording, calendar scheduling, persistent chat, waiting-room admission, or a dedicated AI service. Those are not silently included by the meeting UI. The database participant authorization field provides a future access-control point, but no management screen for admitting or removing participants has been added.
