# Encore — Event Ticket Booking System

A full-stack event discovery and ticket-booking application built for the Incubyte TDD Kata. Encore combines a responsive React single-page application with a FastAPI REST API and a persistent SQL database. The product experience is deliberately simple; the backend is designed around explicit business rules and safe inventory updates.

> **Assessment integrity:** This repository is a fresh implementation for the supplied assessment. Review every design choice, run the tests, and be prepared to explain the implementation. The `prompts/` directory contains instructions for adding the exact, unedited AI conversation exports required by the brief; it intentionally does not contain fabricated exports.

## Product capabilities

- Email/password registration and login with PBKDF2-HMAC-SHA256 password hashing and signed JWT access tokens.
- Role-based authorization: standard users can discover and book; administrators can create, update, delete eligible events, and add inventory.
- Upcoming event discovery and search by name, venue, category, date range, and price range.
- Ticket booking with positive-integer validation, past-event protection, inventory checks, and a booking-time price snapshot.
- Booking history and ownership-protected cancellation before event start. Cancellation restores inventory and cannot be repeated.
- Responsive UI with discover, search/filter, booking, and admin workflows.

## Architecture

```text
Browser (React + Vite + Tailwind)
        | HTTPS / JSON + Bearer JWT
        v
FastAPI routes  --->  Auth / role dependencies
        |                       |
        v                       v
SQLAlchemy models & transactional services
        |
        v
SQLite (local) / PostgreSQL (deployment)
```

The API uses a relational schema: `users`, `events`, and `bookings`. Bookings retain the ticket price as `total_price`, so later event price changes do not rewrite purchase history. Event codes have a database uniqueness constraint. Inventory decrement is performed with a conditional SQL `UPDATE` (`seats_available >= requested_tickets`) rather than a read-then-write check, reducing oversell risk under concurrent requests. Cancellation checks ownership and status before restoring inventory.

### Key engineering decisions

1. **Database constraints backstop application validation.** Unique event codes and non-negative event inventory/prices are enforced in the schema as well as the API.
2. **Inventory is updated conditionally.** A single conditional update avoids the classic race where two requests both observe the same last seats. For production PostgreSQL, the same operation remains atomic; the booking write and inventory update execute in one transaction.
3. **Booking history is immutable in meaning.** Each booking stores ticket count, total paid at booking time, timestamp, and status.
4. **Authorization is server-side.** Admin-only operations and booking ownership checks are not trusted to frontend visibility.
5. **Errors are actionable.** Validation, duplicate codes, insufficient seats, ownership, and cancellation-state failures return explicit HTTP status codes and messages.

## Tech stack

- **Frontend:** React 18, Vite, Tailwind CSS, Lucide icons, responsive custom component styling.
- **Backend:** Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2.
- **Database:** SQLite by default; SQLAlchemy connection URL can be changed to PostgreSQL.
- **Security:** PBKDF2-HMAC-SHA256 password hashing, JWT bearer tokens, role-based dependencies.
- **Testing:** pytest, FastAPI TestClient, isolated in-memory SQLite database per test.

## Run locally

### Prerequisites

- Python 3.11 or newer
- Node.js 20 or newer and npm

### 1. Backend

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

# Set a strong secret before running outside local development.
# PowerShell: $env:SECRET_KEY="your-long-random-secret"
# macOS/Linux: export SECRET_KEY="your-long-random-secret"

uvicorn app.main:app --reload
```

API: `http://localhost:8000`  
Interactive API documentation: `http://localhost:8000/docs`  
Health check: `http://localhost:8000/api/health`

Create an administrator in a second terminal after activating the same environment:

```bash
cd backend
# PowerShell
$env:ADMIN_EMAIL="admin@example.com"; $env:ADMIN_PASSWORD="Use-A-Strong-Password"
# macOS/Linux
export ADMIN_EMAIL=admin@example.com
export ADMIN_PASSWORD='Use-A-Strong-Password'
python -m app.seed
```

Register a regular account from the UI. The seed script creates an admin account only when environment credentials are supplied; the application does not expose public self-service admin registration.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. The frontend defaults to `http://localhost:8000/api`. To point it at another API, create `frontend/.env.local`:

```dotenv
VITE_API_URL=https://your-api-host.example/api
```

### 3. Database configuration

The default local database is `backend/ticketing.db`. To use PostgreSQL, install a PostgreSQL driver such as `psycopg[binary]` and set:

```dotenv
DATABASE_URL=postgresql+psycopg://user:password@localhost:5432/encore
```

For production, use managed PostgreSQL, a strong secret from a secrets manager, HTTPS, restrictive CORS origins, migrations (Alembic), rate limiting, structured logging, and a managed deployment pipeline. Do not use the development fallback JWT secret in production.

## API reference

All routes are prefixed with `/api`. Except registration/login/health, routes require `Authorization: Bearer <access_token>`.

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| POST | `/auth/register` | Public | Register standard user |
| POST | `/auth/login` | Public | Login and receive JWT |
| GET | `/auth/me` | Authenticated | Current user profile |
| GET | `/events` | Authenticated | Upcoming events |
| GET | `/events/search` | Authenticated | Search/filter events |
| POST | `/events` | Admin | Create event |
| PUT | `/events/{id}` | Admin | Update event |
| DELETE | `/events/{id}` | Admin | Delete event without booking history |
| POST | `/events/{id}/book` | Authenticated | Book requested ticket count |
| POST | `/events/{id}/add-seats` | Admin | Increase event inventory |
| GET | `/bookings/me` | Authenticated | Current user's bookings |
| POST | `/bookings/{id}/cancel` | Owner | Cancel before event starts |

Search query parameters: `name`, `venue`, `category`, `date_from`, `date_to`, `min_price`, `max_price`.

Example booking request:

```json
{ "tickets": 2 }
```

Example add-seats request:

```json
{ "seats": 50 }
```

## Business rules and edge cases

- Event codes are normalized to uppercase and unique. Duplicate create/update attempts return `409 Conflict`.
- Ticket quantity must be an integer of at least one (Pydantic validation); quantity greater than inventory returns `409` without decrementing seats.
- Past or started events cannot be booked. The UI disables booking for these events; the API independently enforces the rule.
- Successful bookings store user, event, tickets, total price, booking timestamp, and `confirmed` status.
- Only the booking owner can cancel. Cancellation is only allowed before the event starts; it marks the booking `cancelled` and restores the seats.
- A cancelled booking cannot be cancelled a second time.
- Events with booking history cannot be hard-deleted, preserving historical booking references.

## Testing and TDD

Run from `backend/`:

```bash
pytest -q
```

The 13-test suite covers registration, duplicate email, invalid login, admin authorization, duplicate event code, booking price snapshot, inventory decrement/restoration, invalid ticket quantities, booking ownership, search filters, and unauthenticated booking. Tests use a fresh in-memory SQLite database and do not touch the local development database.

**TDD evidence:** The test suite is intentionally written as executable acceptance criteria. For a submitted Git history, develop in small red/green/refactor commits: first commit a failing test for one rule, then the smallest implementation that passes, then a refactor with tests remaining green. Do not claim a red/green commit history unless you actually create it and can show it.

## Screenshots

Add genuine screenshots captured from your locally running application to `docs/screenshots/` before submission. Recommended captures:

1. Event discovery page at desktop width.
2. Search/filter state.
3. Booking confirmation or My Bookings page.
4. Admin event creation/edit form.
5. Mobile responsive layout.

The assessment asks for screenshots of the final application; this repository does not use mock screenshots in place of a running product.

## My AI Usage

This project was developed with assistance from **ChatGPT (OpenAI)**. AI assistance was used to help interpret the assessment brief, brainstorm the API and data model, draft implementation scaffolding, identify edge cases, and review documentation and test coverage. The developer must review, run, understand, and take responsibility for every submitted line of code.

**How AI was used:**
- Translated the written assessment into a feature checklist and acceptance criteria.
- Explored API boundaries, relational entities, validation rules, and error semantics.
- Assisted with drafting frontend structure, backend scaffolding, and test scenarios.
- Helped review edge cases such as duplicate event codes, invalid quantities, inventory races, cancellation ownership, and past-event restrictions.

**Reflection:** AI accelerated initial exploration and reduced time spent on repetitive scaffolding. It does not replace engineering judgement: generated code must be inspected, tested, and adapted. In particular, correctness of inventory updates, authorization boundaries, transaction behavior, and the actual test results must be verified by the developer. During the assessment discussion, I will be able to explain the design trade-offs and the limitations described in this README.

**Conversation records:** The assessment requires complete, unedited AI chat exports in `prompts/`. Place the exact export for every AI session used in this assessment in that folder. If an export is unavailable, follow the assessment's instruction to paste the complete conversation into a file named for the tool. Do not summarize or alter the conversation history. Redact only credentials, personal information, and local file paths as permitted by the brief. See [`prompts/README.md`](prompts/README.md).

## Repository hygiene and submission checklist

- [ ] Create a new public GitHub repository (or Git bundle) specifically for this kata.
- [ ] Make the first commit after receiving the assessment; do not reuse an older assessment repository.
- [ ] Commit in meaningful increments, with accurate AI co-author trailers on commits where AI was used. Use the exact AI tool name and a valid noreply address; do not fabricate authorship metadata.
- [ ] Add genuine, unedited AI conversation exports to `prompts/`.
- [ ] Run `pytest -q` and include the actual test report.
- [ ] Capture real screenshots and add them under `docs/screenshots/`.
- [ ] Review secrets, environment variables, CORS, and deployment configuration before publishing.
- [ ] Be prepared to explain the data model, atomic inventory decrement, cancellation rules, security model, tests, and AI-assisted workflow.

## License

For assessment and demonstration purposes. Add a license if you intend to distribute this project beyond the assessment.
