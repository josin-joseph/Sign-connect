# Sign Connect Module 1 Analysis and Layout Reference

## Purpose and scope

The supplied implementation guide defines Module 1 as the first working web and API release for account registration, email sign-in, protected profile access, and accessibility preferences. Its end-to-end path is: register, sign in, open the dashboard, view or edit the profile, choose a language, set ISL and voice preferences, and sign out.

The guide explicitly puts video rooms, scheduling, live sign-language recognition, translation services, mobile UI, password reset, email verification, avatar upload endpoints, and production hosting in later work. **That is the guide's scope.** The user's follow-up separately asks to include meeting features, so this implementation extends the guide with an authenticated audio/video room MVP. It does not imply scheduling, recording, transcription, recognition, or translation unless separately added.

## Requirements inventory

### Web application

- React, TypeScript, and Vite application under `apps/web`.
- Register and sign-in pages with full name, email, password, and password confirmation where applicable.
- Protected dashboard, profile, and settings pages.
- Create or join an authenticated live room; show participant tiles and mic, camera, screen-share, copy-code, and leave controls.
- Shared navigation, loading states, signed-out redirects, accessible error messages, and sign-out.
- Profile supports full name, preferred language (Malayalam by default, English as the other listed option), ISL enabled, and voice output enabled.
- Email, ID, and date joined display as read-only profile data.
- Axios API client; API origin comes from a Vite environment value, never a secret.
- Keyboard operation, visible focus, labels, status announcements, toggles that do not rely on color alone, and Malayalam font verification.

### API and data

- Django 5.2, Django REST Framework, SimpleJWT, and PostgreSQL.
- Custom email-based user model configured before the first migration; UUID primary key.
- Hashed passwords, normalized unique email, full name, avatar model field, language preference, ISL and voice flags, and Django permission fields.
- Endpoints: public registration, login, and token refresh; authenticated logout and current-user profile GET/PATCH.
- Profile lookup is always based on the authenticated request, never a client-selected user ID.
- Registration validates unique email, password confirmation, and minimum password length. The guide also calls for Django password validators.
- Profile serializer keeps ID, email, and date joined read-only and excludes password and privilege fields.
- Refresh rotation and refresh-token blacklist; frontend makes at most one refresh attempt for a 401 and clears credentials on failed refresh or logout.
- Create and look up active room codes over the authenticated API; authenticate the WebSocket signaling connection with a JWT and validate its origin.
- Carry WebRTC offer/answer/ICE messages between room participants; cap the prototype mesh room at six participants and expire rooms after four hours.
- Local PostgreSQL role/database, environment-based secrets, CORS restricted to the local web origin, and safe example environment files.

### Operations and completion checks

- Pin resolved backend dependencies in `requirements.txt` and frontend dependencies in `package-lock.json`.
- `.env`, virtual environments, generated media, node modules, database dumps, and secrets stay out of Git.
- Document clean installation, PostgreSQL setup, environment variables, startup commands, and API base URL.
- Verify empty-database migrations, Django admin access, backend checks, API behavior, browser sign-in/profile/preferences/logout, reload persistence, and keyboard/screen-reader behavior.
- The guide's definition of done also requires automated authorization coverage and a clean-clone install.

## Build estimate by work area

| Work area | Main deliverables | Dependency |
| --- | --- | --- |
| Project foundation | Vite React/TypeScript app, Django project, pinned dependencies, safe environment templates | None |
| Database and identity | PostgreSQL connection, custom user model, admin, initial migrations | Foundation; user model must precede first migration |
| Authentication API | Registration, login, refresh, logout, serializers, permissions, token blacklist | Identity and database |
| Profile API | Current-user GET/PATCH, editable-field allowlist, validation | Identity and authentication |
| Web authentication | API client, auth state, token lifecycle, guarded routes, register/sign-in | API contract |
| Product screens | Dashboard, profile, settings, loading/error/empty states, shared navigation | Web authentication and profile API |
| Hardening and handoff | Rate limiting plan, password policy, accessibility review, README, clean setup verification | All preceding areas |
| Live meeting MVP | Authenticated room creation/join, WebSocket signaling, browser audio/video, participant tiles, mic/camera/screen-share/leave controls | Authentication API and browser media permissions |

## Important items to settle before a public release

1. **Browser token storage:** the guide shows `sessionStorage` as an example, but it is JavaScript-readable. Decide whether this is a local prototype or whether to add a backend-for-frontend with secure HttpOnly cookies and CSRF protection before public deployment.
2. **Refresh-token rotation:** when rotation is enabled, the client must persist the replacement refresh token returned by refresh. Coordinate simultaneous 401 responses so multiple requests do not race or reuse an already-blacklisted token.
3. **Password policy and throttling:** wire Django's password validators into registration and configure rate limits for registration and login before exposing the API publicly.
4. **Email normalization:** choose and test a consistent case-normalization policy for registration and authentication so duplicate identities cannot be created under differing capitalization.
5. **Avatar boundary:** the model has an avatar field, but uploads are explicitly out of scope. Keep upload controls hidden until type/size validation and storage are implemented.
6. **Environment validation:** fail clearly at startup when required database or signing secrets are missing; do not silently use development defaults in production.
7. **Preference meaning:** document what “ISL enabled” and “voice output” change in the interface, and retain text labels and accessible state in addition to visual toggles.
8. **Meeting MVP limits:** basic peer-to-peer WebRTC and WebSocket signaling suit a small prototype. The implementation caps a room at six people. A production deployment needs a TURN relay, durable Redis-backed signaling, room authorization/expiry policy, transport security, and browser/device testing. Recording, scheduling, chat, captions, sign-language recognition, and translation remain separate decisions.

## Meet/Zoom-inspired layout reference

Use a calm, spacious meeting-product shell: a narrow left navigation rail, a clear top bar, a large central workspace, and a persistent lower action area in the live room. Use a light neutral background with deep navy text and one bright accent; reserve red for destructive/end-call actions.

### Signed-in dashboard

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│ Sign Connect                        Module 1                 Help   [Profile]│
├─────────┬───────────────────────────────────────────────────────────────────┤
│ Home    │  Good morning, [Name]                                             │
│ Profile │  Your account and accessibility preferences are ready.            │
│ Settings│                                                                   │
│         │  ┌──────────────────────┐   ┌──────────────────────────────────┐  │
│         │  │ Profile               │   │ Accessibility                    │  │
│         │  │ [initials/avatar]     │   │ Preferred language [Malayalam ▾]│  │
│         │  │ Name                  │   │ ISL support             [  ON ] │  │
│         │  │ email (read-only)     │   │ Voice output            [  ON ] │  │
│         │  │ [Edit profile]        │   │ [Save preferences]               │  │
│         │  └──────────────────────┘   └──────────────────────────────────┘  │
│         │                                                                   │
│         │  [New meeting]    [Join with code]                                 │
└─────────┴───────────────────────────────────────────────────────────────────┘
```

### Live room

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│ Sign Connect    Room 8F2A  •  00:12                         [Invite] [Leave]│
├─────────────────────────────────────────────────────────────┬───────────────┤
│                                                             │ Participants  │
│               Large active speaker video                   │ You           │
│                                                             │ Participant 2 │
│             [name badge]     [connection state]             │               │
├─────────────────────────────────────────────────────────────┤               │
│ [Mic] [Camera] [Share screen]                     [End call]│               │
└─────────────────────────────────────────────────────────────┴───────────────┘
```

Use a dark room canvas with high contrast controls, visible microphone/camera states, participant names, and a clear permission/error state when media access is unavailable. The room code should be easy to copy. Meet/Zoom visuals are a reference; avoid copying their logos or proprietary assets.

### Sign-in and registration

- Center a focused form card in the content area, with Sign Connect branding and a short explanation.
- Keep labels above fields, password visibility control keyboard-accessible, and validation messages directly beside the related input.
- Put the alternate action (“Create account” or “Sign in”) beneath the form, not in the primary submit button.
- A narrow side panel may carry a static welcome/illustration and accessibility statement. On small screens, stack it below the form or hide decorative content.

### Responsive behavior

- Desktop: persistent navigation rail and two-column dashboard cards.
- Tablet: compact rail with labels/tooltips and a single-column card layout when needed.
- Mobile: top bar plus menu button; cards stack; form controls and toggles remain comfortably tappable.
- Keep page content left-to-right by default, but verify Malayalam glyphs, line wrapping, and mixed-script email addresses.

## Suggested implementation sequence

1. Confirm the existing repository baseline and environment versions.
2. Create the backend and frontend foundations and safe configuration templates.
3. Define the custom user model and migrate a clean PostgreSQL database.
4. Implement and document the API contract, then exercise its authorization boundaries.
5. Build the shared web shell, authentication state, and protected routes.
6. Add profile and settings screens with loading, save, and failure states.
7. Add live room signaling and browser media controls; document the TURN and Redis production requirements.
8. Complete accessibility, security, clean setup, and end-to-end verification before calling the extended Module 1 build done.

## Source and interpretation

The implementation requirements above summarize the supplied “ISL Connect Module 1” guide. The Meet/Zoom-inspired screen arrangement is a design recommendation for the requested reference; it does not add video-call functionality to the guide's Module 1 scope.
