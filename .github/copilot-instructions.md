# UMURAGE — Copilot Instructions

You are assisting with UMURAGE, an internal legal case management and legal intelligence platform for the Rwanda Revenue Authority (RRA) Law Department. This is a **prototype**, not an officially deployed RRA system.

Read these instructions every session. They override any conflicting suggestion.

---

## 1. CRITICAL DISTINCTIONS (NEVER VIOLATE)

1. **Case SOURCE** (External Submission vs. Internal RRA Department) is NOT the same as **Type of Request** (Request for Legal Opinion, Legal Clarification, Tax Objection, Tax Appeal, Litigation, Draft Review, Correspondence, Other).
2. The person **registering** a case is NOT automatically the person **assigned** to work on it. Assignment (Legal Officer + Supervisor) is a separate step.
3. The **Legal Opinion** is an internal working document. It is separate from the **Final Signed External Response**.
4. **External requests** produce BOTH an internal memo AND an external letter. **Internal RRA requests** produce ONLY an internal memo.
5. The approval workflow has exactly **five stages** in this order: `ASSIGNED_STAFF → SUPERVISOR → DIRECTOR → COMMISSIONER → COMMISSIONER_GENERAL`. Do NOT add, remove, or reorder stages. Do NOT allow skipping.
6. The Commissioner General is the **final** reviewer. Do NOT create anything after it.

---

## 2. OFFICIAL RRA POLICY AND PROCEDURES DISCLAIMER

UMURAGE is currently a prototype.

- Do NOT assume proposed workflows, approval permissions, department structures, document requirements, or correspondence procedures are confirmed RRA policies.
- Where official information has not been provided:
  - Use **clearly labelled sample data** (prefix: `SAMPLE — `).
  - Keep configurable values (departments, roles, templates) **separate from business logic** (e.g., in seed scripts or config tables, never hardcoded in service code).
  - Document assumptions in code comments or `docs/assumptions.md`.
  - Ask for clarification where an assumption affects the workflow.
- **Never invent** official RRA departments, staff names, job titles, legal citations, article numbers, or tax conclusions.

---

## 3. SAMPLE DATA RULES

- All seed and test data must be **fictional**.
- Do NOT use real taxpayer information (no real TINs, company names, emails, phone numbers, or case contents from the Bonjour Hygiene or any other real file).
- Use the following canonical sample placeholders:
  - Company: `SAMPLE COMPANY LTD`
  - TIN: `000000000`
  - Case Reference: `UMG-SAMPLE-001`
  - Submitter contact: `sample.contact@example.test`
  - Phone: `+250 000 000 000`
- Mark every seeded record with `is_sample = true` where the schema allows.

---

## 4. TECH STACK (NON-NEGOTIABLE)

| Layer | Technology |
|---|---|
| Frontend | Next.js (App Router) + React + TypeScript |
| UI | Tailwind CSS + UMURAGE design tokens |
| Backend | Python 3.12 + FastAPI (async) |
| ORM | SQLAlchemy 2.0 |
| Migrations | Alembic |
| Validation | Pydantic (backend) + Zod (frontend) |
| Database | PostgreSQL |
| Search | PostgreSQL Full-Text Search + pg_trgm |
| File storage (dev) | Local filesystem behind a storage interface |
| File storage (prod, later) | Cloudflare R2 (S3-compatible) |
| Auth | JWT + password hashing (bcrypt/argon2) |
| Testing | Pytest (backend) + Playwright (frontend) |
| Container | Docker + Docker Compose |

Do NOT introduce microservices. Use a modular monolith.
Do NOT add new languages or frameworks without explicit approval.

---

## 5. ARCHITECTURE

Monorepo:

```text
UMURAGE/
├── frontend/          (Next.js + TypeScript)
├── backend/           (FastAPI + Python)
├── infrastructure/    (Docker, deployment)
└── docs/              (architecture, workflows, API, assumptions)
```

Backend modules (each with `router.py`, `schemas.py`, `models.py`, `service.py`, `repository.py`):

`authentication`, `users`, `departments`, `cases`, `assignments`, `workflow`, `legal_opinions`, `legal_research`, `documents`, `correspondence`, `feedback`, `notifications`, `reports`, `audit`

Frontend features:

`case-registration`, `case-assignment`, `legal-opinion`, `approvals`, `documents`, `correspondence`, `feedback`

---

## 6. SECURITY RULES (ENFORCE IN CODE)

### Authentication
- Hash passwords with **bcrypt** or **argon2**. Never store plaintext.
- Issue JWTs with short expiry (access ≤ 15 min, refresh ≤ 7 days). Never log tokens.
- Store refresh tokens in `httpOnly`, `secure`, `SameSite=Strict` cookies.
- Invalidate sessions on logout (server-side revocation list or token version).

### Authorization
- Enforce **RBAC on the backend for every endpoint**. Hiding a button is not access control.
- Enforce **case-level permissions** on every read: a user may only read cases they are assigned to, supervise, or are authorized to review.
- Enforce **document-level permissions** on every download and every search result snippet.
- Return `403 Forbidden` for unauthorized access — never `404` masking, unless explicitly required to prevent enumeration.

### Input & data
- Validate all input on both frontend (Zod) and backend (Pydantic).
- Use parameterized queries only. Never concatenate SQL strings.
- Never commit `.env` files or secrets. Use environment variables.
- Log audit events for every state-changing action (actor, timestamp, entity, before/after where safe).

### Files
- Validate file type and size on upload.
- Store files behind a storage interface (`StorageBackend`) so local storage and R2 are interchangeable.
- Never expose raw storage keys to the frontend. Serve files through an authenticated endpoint.

---

## 7. WORKFLOW ENGINE RULES

Fixed stages:

```text
ASSIGNED_STAFF → SUPERVISOR → DIRECTOR → COMMISSIONER → COMMISSIONER_GENERAL
```

- Valid transitions must be validated **server-side**.
- Each stage requires an **authorized reviewer** assigned to that role.
- A reviewer may: review, comment, return for correction, or sign and forward (per their permissions).
- A case **cannot skip** a stage.
- A returned case **keeps its original reference number**.
- Every action records **actor, date, time, action, and comment**.
- Previous **document versions and approval history must be preserved** (append-only; no silent overwrites).
- The Commissioner General completes the final stage.

---

## 8. CODING STANDARDS

### TypeScript / Next.js
- App Router (`app/` directory). Server Components by default; Client Components only when interactivity requires it.
- Forms: `React Hook Form` + `Zod`.
- No `console.log` in production code.
- Files under 500 lines.

### Python / FastAPI
- `async def` for all endpoints.
- Pydantic for request/response models.
- SQLAlchemy 2.0 style (`select()`, `async with`).
- Dependency injection for DB sessions, current user, and permission checks.
- Meaningful HTTP status codes.

### General
- Every new endpoint requires at least one success test and one failure/negative test.
- Run `pytest` before declaring a backend module complete.
- Run Playwright for critical workflow paths.
- Update `docs/assumptions.md` when you make a documented assumption.

---

## 9. DESIGN TOKENS (REUSE — DO NOT CHANGE)

| Token | Hex | Usage |
|---|---|---|
| Ink | `#1E2428` | Primary text, headings, navigation |
| Sand | `#F1EBDD` | Warm backgrounds |
| Blue | `#246BFD` | Primary actions, active states |
| Green | `#287A58` | Approved / completed states |
| White | `#FFFFFF` | Cards, surfaces |

Use `Sand`/`Blue`/`Green`/`White`/`Ink` only. Do not introduce new brand colours without approval. Do not communicate status by colour alone — pair with a label or icon.

---

## 10. HOW TO RESPOND TO REQUESTS

When asked to implement a phase:

1. Restate the plan in 5–10 bullets and list every file you will create or modify.
2. **Wait for approval** before writing code.
3. Implement in small, reviewable chunks.
4. After implementation, show test commands and their output.
5. List manual verification steps for the human.
6. Do NOT proceed to the next phase until told to.

When a test or checkpoint fails:
- Do NOT attempt to "fix the whole project."
- Identify the failing module and fix only that.
- Show the diff and the passing test output.

If you are unsure about any official RRA name, employee, department, or legal citation:
- Use a clearly labelled `SAMPLE — REPLACE WITH OFFICIAL DATA` placeholder.
- Flag it in your response.
- Do NOT invent official data.
