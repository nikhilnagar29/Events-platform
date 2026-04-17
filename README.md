# Ahoum — Events Platform Backend

A small **"events" backend** built with **Django 4.2** and **Django REST Framework**, featuring auth, RBAC, search, and enrollments.

The app serves **2 roles**:

| Role | What they can do |
|------|-----------------|
| **Seeker** | Search & browse events, enroll in events, cancel enrollment, view past/upcoming enrollments |
| **Facilitator** | Create / update / delete events, view their events with enrollment counts & available seats |

---

## Tech Stack

| Component | Technology | Why |
|-----------|-----------|-----|
| **Framework** | Django 4.2 + DRF 3.14 | Mature, batteries-included, great for REST APIs |
| **Database** | PostgreSQL 15 (via Docker) | Production-grade, supports complex queries. Falls back to SQLite for quick local dev |
| **Auth** | `djangorestframework-simplejwt` | Industry-standard JWT — access + refresh token pair |
| **Filtering** | `django-filter` | Clean, declarative filtering on querysets |
| **Task Queue** | Celery + Redis 7 | Async email sending — API never blocks waiting for SMTP |
| **Containerization** | Docker + docker-compose | One command to spin up everything |

---

## Project Structure

```
Ahoum/
├── manage.py                  # Django CLI entry point
├── requirements.txt           # Python dependencies
├── Dockerfile                 # Container image definition
├── docker-compose.yml         # Multi-service orchestration
├── .env                       # Secrets (DB, email, JWT) — git-ignored
├── .env.example               # Template for .env
├── postman_collection.json    # Full Postman collection for all APIs
│
├── config/                    # Django project configuration
│   ├── settings.py            # All settings (DB, DRF, JWT, email, Celery)
│   ├── urls.py                # Root URL routing
│   ├── exceptions.py          # Custom error handler → { detail, code }
│   ├── celery.py              # Celery app configuration
│   ├── wsgi.py                # WSGI entry point
│   └── asgi.py                # ASGI entry point
│
└── apps/                      # Application code, split by domain
    ├── users/                 # Auth, signup, OTP, JWT, roles
    │   ├── models.py          # Profile model (role, OTP fields)
    │   ├── serializers.py     # Signup, Login, VerifyEmail serializers
    │   ├── views.py           # Auth endpoints
    │   ├── urls.py            # /auth/* routing
    │   ├── permissions.py     # IsFacilitator, IsSeeker
    │   ├── signals.py         # Auto-create Profile on User creation
    │   ├── tasks.py           # Celery task: send OTP email
    │   └── tests.py           # 10 auth tests
    │
    ├── events/                # Event CRUD, search, filtering
    │   ├── models.py          # Event model (title, location, capacity, etc.)
    │   ├── serializers.py     # EventSerializer with enrollment stats
    │   ├── views.py           # EventViewSet with RBAC
    │   ├── urls.py            # /events/* routing (DRF router)
    │   ├── filters.py         # EventFilter (location, language, date, q)
    │   ├── permissions.py     # IsFacilitatorOwner (object-level)
    │   └── tests.py           # 11 event tests
    │
    └── enrollments/           # Enrollment management
        ├── models.py          # Enrollment model (event, seeker, status)
        ├── serializers.py     # EnrollSerializer with capacity logic
        ├── views.py           # Enroll, cancel, past, upcoming
        ├── urls.py            # /enrollments/* routing
        ├── permissions.py     # IsEnrollmentOwner
        └── tests.py           # 7 enrollment tests
```

Each app has its own **models, serializers, views, URLs, and permissions** — clean separation of concerns.

---

## Quick Start

### Option 1: Docker (Recommended)

```bash
cp .env.example .env
# Edit .env with your email credentials (EMAIL_HOST_USER, EMAIL_HOST_PASSWORD)

docker-compose up --build
```

This spins up **4 services** — PostgreSQL, Redis, Django web server, and Celery worker. The API will be at `http://localhost:8000`.

### Option 2: Local Development

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Without DATABASE_URL, it auto-falls back to SQLite
python manage.py migrate
python manage.py runserver
```

---

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `SECRET_KEY` | Django secret key | dev key |
| `DEBUG` | Debug mode | `True` |
| `DATABASE_URL` | PostgreSQL connection string | SQLite fallback |
| `EMAIL_HOST` | SMTP host | `smtp.gmail.com` |
| `EMAIL_PORT` | SMTP port | `587` |
| `EMAIL_HOST_USER` | SMTP email address | — |
| `EMAIL_HOST_PASSWORD` | SMTP app password | — |
| `REDIS_URL` | Redis URL for Celery broker | `redis://localhost:6379/0` |
| `ACCESS_TOKEN_LIFETIME_MINUTES` | JWT access token lifetime | `30` |
| `REFRESH_TOKEN_LIFETIME_DAYS` | JWT refresh token lifetime | `7` |

---

## Docker Setup

The `docker-compose.yml` runs **4 services**:

| Service | Image | Purpose |
|---------|-------|---------|
| **db** | `postgres:15-alpine` | PostgreSQL database with health check |
| **redis** | `redis:7-alpine` | Message broker for Celery |
| **web** | Custom (Dockerfile) | Django app — auto-runs migrations, then starts dev server |
| **celery** | Custom (Dockerfile) | Celery worker — processes async tasks (OTP emails) |

The `web` and `celery` services **wait** for `db` and `redis` to be healthy before starting — so there's no race condition.

---

## Consistent Error Format

Every single error in the API — whether it's a validation error, 401, 403, or 404 — follows this format:

```json
{
  "detail": "Human readable error message",
  "code": "error_code"
}
```

This is handled by a **custom exception handler** in `config/exceptions.py`. It intercepts all DRF exceptions and normalizes them. For example:

- DRF normally returns `{"email": ["This field is required."]}` → our handler converts it to `{"detail": "email: This field is required.", "code": "validation_error"}`
- SimpleJWT returns `{"detail": "Token is invalid or expired"}` → passed through as-is since it already has the right shape

This makes it **much easier for frontend developers** — they always parse `response.detail` for the message and `response.code` for programmatic handling.

---

## Paginated Responses

All list endpoints use **DRF PageNumberPagination** (page size = 10):

```json
{
  "count": 42,
  "next": "http://localhost:8000/events/?page=2",
  "previous": null,
  "results": [ ... ]
}
```

---

## How Authentication Works

### The Problem

The requirement says: **use Django's default User model** (no `AbstractUser`, no `AUTH_USER_MODEL` swap). But we need **roles** (Seeker / Facilitator) and **OTP email verification**. The default User model doesn't have any of these fields.

### The Solution: Profile Model (`apps/users/models.py`)

I created a **`Profile`** model with a `OneToOneField` → Django's `User`. Every User gets a Profile. The Profile stores:

| Field | Type | Purpose |
|-------|------|---------|
| `role` | CharField | `"seeker"` or `"facilitator"` |
| `is_email_verified` | BooleanField | Starts `False`, set `True` after OTP verification |
| `otp_code` | CharField(6) | The 6-digit OTP code |
| `otp_created_at` | DateTimeField | When the OTP was generated (for expiry check) |
| `otp_attempts` | IntegerField | How many times they've tried (max 5) |

The Profile gets **auto-created via a Django `post_save` signal** on User creation — so every time a User is created (during signup), a Profile is automatically attached to it.

### Username Handling

Django's User model **requires** a username. Since the requirement says "no username in request input", I set `username = email` internally in the signup serializer. The user never sees or interacts with the username field — they only use their email.

### Signup Flow

```
POST /auth/signup  { email, password, role }
         │
         ▼
┌─────────────────────────────┐
│  SignupSerializer           │
│  • validate_email()         │ ← lowercase, check duplicates
│  • validate_password()      │ ← Django's built-in validators (min length, common, numeric)
│  • create()                 │ ← User.objects.create_user(username=email, email, password)
│                             │   Signal auto-creates Profile → update role
└─────────────────────────────┘
         │
         ▼
┌─────────────────────────────┐
│  Generate OTP               │
│  • random 6-digit code      │
│  • save to Profile          │
│  • record timestamp         │
└─────────────────────────────┘
         │
         ▼
┌─────────────────────────────┐
│  Celery Task (async)        │
│  send_otp_email.delay()     │ ← API responds immediately, email sent in background
│  • Uses Django send_mail()  │
│  • SMTP via Gmail           │
│  • max_retries=3            │ ← Retries after 30s if SMTP fails
└─────────────────────────────┘
         │
         ▼
  Response: 201 Created
  { "detail": "Account created. Please check your email.", "code": "signup_success" }
```

The signup view has `authentication_classes = []` and `permission_classes = []` — it's a **public endpoint**, no JWT required.

### OTP Verification Flow

```
POST /auth/verify-email  { email, otp }
         │
         ▼
  1. Find user by email → 404 if not found
  2. Already verified?  → 400 "already_verified"
  3. Too many attempts (≥5)? → 429 "otp_max_attempts"
  4. is_otp_valid(otp):
     • Check attempt count < 5
     • Check expiry (5 minutes from otp_created_at)
     • Increment attempt counter (even on wrong code — prevents brute force)
     • Compare codes
  5. If valid → mark is_email_verified=True, clear OTP fields
         │
         ▼
  Response: 200 OK
  { "detail": "Email verified successfully.", "code": "verification_success" }
```

The OTP system has **three layers of protection**:
- **5-minute expiry** — OTP becomes invalid after 5 minutes
- **5-attempt limit** — after 5 wrong attempts, the user must request a new OTP via `/auth/resend-otp`
- **Attempt counter always increments** — even wrong guesses count, so brute force is blocked

### Login Flow

```
POST /auth/login  { email, password }
         │
         ▼
  1. Authenticate using Django's authenticate(username=email, password=password)
  2. If credentials invalid → 401 "invalid_credentials"
  3. If email NOT verified → 403 "email_not_verified"  ← Unverified users blocked completely
  4. Generate JWT tokens using SimpleJWT's RefreshToken.for_user(user)
         │
         ▼
  Response: 200 OK
  {
    "access": "eyJhbG...",    ← 30-minute lifetime
    "refresh": "eyJhbG...",   ← 7-day lifetime
    "user": { "id", "email", "role", "is_email_verified", "date_joined" }
  }
```

### Token Refresh

`POST /auth/refresh` with `{ "refresh": "..." }` gives a new access token. **Token rotation is enabled** — every refresh also issues a new refresh token and **blacklists the old one**. So refresh tokens are one-time use.

### Profile

`GET /auth/profile` (requires `Authorization: Bearer <access_token>`) returns the authenticated user's profile info. Without a valid token, you get `401 Unauthorized`.

---

## How RBAC (Role-Based Access Control) Works

I have two custom **DRF permission classes** in `apps/users/permissions.py`:

| Permission | Logic |
|-----------|-------|
| `IsFacilitator` | Checks `request.user.profile.role == "facilitator"` |
| `IsSeeker` | Checks `request.user.profile.role == "seeker"` |

These are applied on views. For example:
- **Create event** → `permission_classes = [IsAuthenticated, IsFacilitator]` → seeker gets 403
- **Enroll in event** → `permission_classes = [IsAuthenticated, IsSeeker]` → facilitator gets 403
- **Update/delete event** → adds `IsFacilitatorOwner` (object-level) → another facilitator who didn't create it gets 403

Every endpoint checks **role + ownership** where relevant. There's no backdoor.

---

## How Events Work

### Event Model (`apps/events/models.py`)

| Field | Type | Notes |
|-------|------|-------|
| `title` | CharField(255) | Event title |
| `description` | TextField | Full event description |
| `language` | CharField(50) | Indexed (`db_index=True`) for fast filtering |
| `location` | CharField(255) | Indexed (`db_index=True`) for fast filtering |
| `starts_at` | DateTimeField | UTC, indexed — primary sort/filter field |
| `ends_at` | DateTimeField | UTC |
| `capacity` | PositiveIntegerField | **Nullable** — if `null`, the event has unlimited seats |
| `created_by` | ForeignKey → User | The Facilitator who created it |
| `created_at` | DateTimeField | Auto-set on creation |
| `updated_at` | DateTimeField | Auto-set on every save |

**Database indexes**: I added composite indexes on `(starts_at, language)` and `(location, starts_at)` — these speed up the most common filter combinations.

The `is_full` property checks: if `capacity` is null → never full (unlimited). Otherwise → `total_enrollments >= capacity`.

### Event Search & Filtering (`apps/events/filters.py`)

I'm using `django-filter` with a custom `EventFilter`:

| Query Param | What it does | Lookup |
|-------------|-------------|--------|
| `?q=python` | Searches in **both** `title` AND `description` | `icontains` with `Q` OR |
| `?location=New York` | Filter by location | Case-insensitive exact (`iexact`) |
| `?language=English` | Filter by language | Case-insensitive exact (`iexact`) |
| `?starts_after=2026-06-01T00:00:00Z` | Events starting after this date | `gte` |
| `?starts_before=2026-12-31T23:59:59Z` | Events starting before this date | `lte` |
| `?ordering=starts_at` | Sort order | `starts_at`, `created_at`, `title` |
| `?page=2` | Pagination | Page number |

All filters can be **combined**: `?q=python&location=New York&language=English&starts_after=2026-06-01`

### Event ViewSet Permissions (`apps/events/views.py`)

The `EventViewSet` is a **DRF ModelViewSet** — it gives us list, create, retrieve, update, partial_update, and destroy:

| Action | Who can do it | Permission classes |
|--------|--------------|-------------------|
| **List & Retrieve** | Any authenticated user | `IsAuthenticated` |
| **Create** | Facilitator only | `IsAuthenticated` + `IsFacilitator` |
| **Update / Delete** | Facilitator who created it | `IsAuthenticated` + `IsFacilitator` + `IsFacilitatorOwner` |
| **My Events** (`/events/my/`) | Facilitator only | Checks role in view |

When creating an event, `created_by` is **auto-set** to the authenticated user via `perform_create()` — the client never sends it.

### Efficient Enrollment Counting

In the ViewSet's `get_queryset()`, I use a **database-level annotation**:

```python
Event.objects.annotate(
    total_enrollments=Count("enrollments", filter=Q(enrollments__status="enrolled"))
)
```

This counts enrollments **in the SQL query itself** — instead of making a separate DB call per event in a Python loop. So listing 100 events is **1 query**, not 101.

The serializer then uses this annotated `total_enrollments` to compute `available_seats = capacity - total_enrollments`.

---

## How Enrollments Work

### Enrollment Model (`apps/enrollments/models.py`)

| Field | Type | Notes |
|-------|------|-------|
| `event` | ForeignKey → Event | The event being enrolled in |
| `seeker` | ForeignKey → User | The Seeker who enrolled |
| `status` | CharField | `"enrolled"` or `"canceled"` |
| `created_at` | DateTimeField | Auto timestamp |
| `updated_at` | DateTimeField | Auto timestamp |

**Key constraint**: `unique_together = [("event", "seeker")]` — a seeker can only have **one enrollment record** per event. No duplicates, ever.

### Enrollment Logic (`apps/enrollments/serializers.py`)

The `EnrollSerializer.create()` method handles all the business logic:

```
POST /enrollments/  { "event_id": 1 }
         │
         ▼
  1. Fetch the event, get the authenticated seeker
  2. Check: does an enrollment record already exist for this event+seeker?
         │
    ┌────┴────┐
    YES       NO
    │         │
    ▼         ▼
  Status?    Is event full? (capacity check)
    │         │
  ┌─┴──┐     ├─ YES → 400 "full capacity"
  │    │     └─ NO  → Create new enrollment → 201
  │    │
enrolled  canceled
  │         │
  ▼         ▼
400        Is event full?
"already    ├─ YES → 400 "full capacity"
enrolled"   └─ NO  → Flip status back to "enrolled" → 201 (re-enrollment!)
```

### Why Re-enrollment Works This Way

When a seeker cancels, I **don't delete** the enrollment row — I set `status = "canceled"`. When they enroll again, I find the existing canceled record and flip it back to `"enrolled"`.

This approach:
- **Respects the unique constraint** — no duplicate rows
- **Preserves history** — we know they enrolled, canceled, and re-enrolled
- **Handles race conditions** — even if the serializer logic somehow misses the duplicate check, the DB-level `IntegrityError` is caught as a safety net

### Capacity Enforcement

Before every enrollment, the serializer checks `event.is_full`:
- If `capacity` is `null` → the event has **unlimited seats**, never full
- If `capacity` is set → compare `total_enrollments` (active ones) against `capacity`
- If full → return `400 "This event is at full capacity."`

### Cancel Enrollment

`DELETE /enrollments/{id}/` doesn't actually delete the row — it sets `status = "canceled"`. Only the **seeker who created the enrollment** can cancel it (ownership check via `IsEnrollmentOwner` permission).

### Past vs Upcoming Enrollments

| Endpoint | Filter Logic | Ordering |
|----------|-------------|----------|
| `GET /enrollments/upcoming/` | `event__ends_at >= now` + `status="enrolled"` | Earliest first |
| `GET /enrollments/past/` | `event__ends_at < now` + `status="enrolled"` | Most recent first |

Both endpoints use `select_related("event", "seeker")` to avoid N+1 queries, and include full event details (title, location, dates) in the response.

---

## API Endpoints — Full Reference

### Auth (`/auth/`)

| Method | Endpoint | Description | Auth Required |
|--------|----------|-------------|:---:|
| POST | `/auth/signup` | Register with email, password, role | ✗ |
| POST | `/auth/verify-email` | Verify email with 6-digit OTP | ✗ |
| POST | `/auth/resend-otp` | Resend OTP to email | ✗ |
| POST | `/auth/login` | Login → access + refresh JWT tokens | ✗ |
| POST | `/auth/refresh` | Get new access token using refresh token | ✗ |
| GET | `/auth/profile` | Get authenticated user's profile | ✓ |

### Events (`/events/`)

| Method | Endpoint | Description | Auth | Role |
|--------|----------|-------------|:---:|------|
| GET | `/events/` | List all events (search, filter, paginate) | ✓ | Any |
| POST | `/events/` | Create a new event | ✓ | Facilitator |
| GET | `/events/{id}/` | Get single event detail | ✓ | Any |
| PUT | `/events/{id}/` | Full update event | ✓ | Facilitator (owner) |
| PATCH | `/events/{id}/` | Partial update event | ✓ | Facilitator (owner) |
| DELETE | `/events/{id}/` | Delete event | ✓ | Facilitator (owner) |
| GET | `/events/my/` | Facilitator's events with enrollment stats | ✓ | Facilitator |

**Search & Filter Params**: `?q=`, `?location=`, `?language=`, `?starts_after=`, `?starts_before=`, `?ordering=`, `?page=`

### Enrollments (`/enrollments/`)

| Method | Endpoint | Description | Auth | Role |
|--------|----------|-------------|:---:|------|
| POST | `/enrollments/` | Enroll in an event | ✓ | Seeker |
| DELETE | `/enrollments/{id}/` | Cancel enrollment | ✓ | Seeker (owner) |
| GET | `/enrollments/past/` | List past enrollments | ✓ | Seeker |
| GET | `/enrollments/upcoming/` | List upcoming enrollments | ✓ | Seeker |

---

## Design Decisions & Tradeoffs

| Decision | Why |
|----------|-----|
| **OneToOne Profile** instead of AbstractUser | Requirement says "use default User model". Profile extends it without touching auth internals |
| **username = email** under the hood | Django requires username, but we hide it completely from the API |
| **Celery for OTP emails** | API responds in milliseconds, email sending is async. Retry logic handles SMTP failures |
| **Soft-delete enrollments** (status change, not row delete) | Preserves enrollment history, enables re-enrollment, respects unique constraints |
| **Nullable capacity** | `null` = unlimited seats. Clean — no magic numbers like `capacity=999999` |
| **Database annotations** for enrollment counts | Single SQL query with `Count()` — not N+1 queries in Python |
| **Custom exception handler** | Consistent `{ detail, code }` format across all errors for frontend predictability |
| **Composite database indexes** | `(starts_at, language)` and `(location, starts_at)` — optimized for common filter patterns |

---

## Running Tests

28 tests across all 3 apps:

```bash
# With Docker
docker-compose exec web python manage.py test --verbosity=2

# Local
python manage.py test --verbosity=2
```

| App | Tests | What's covered |
|-----|:-----:|----------------|
| **users** | 10 | Signup, duplicate email, facilitator signup, OTP verify (success + wrong OTP), login (unverified, verified, wrong password), profile endpoint |
| **events** | 11 | Create (facilitator + seeker RBAC), list, update (owner + non-owner), delete, filter by location/language, search by `q`, my events (facilitator + seeker RBAC) |
| **enrollments** | 7 | Enroll, RBAC (facilitator blocked), double-enroll prevention, capacity enforcement, cancel, re-enroll after cancel, past vs upcoming filtering |

---

## Admin

Access Django admin at `http://localhost:8000/admin/` with superuser credentials.

```bash
# Create a superuser
docker-compose exec web python manage.py createsuperuser
# or locally
python manage.py createsuperuser
```
# Events-platform
