# UMURAGE — Master Development Prompt

This file is the phased development plan for UMURAGE. It works together with `.github/copilot-instructions.md`, which contains the permanent rules. Read both before doing anything.

---

## STEP 0 — INSPECT THE WORKSPACE FIRST (MANDATORY BEFORE ANY CODE)

Before making any changes, inspect the existing workspace.

Identify:
- Existing files and folders.
- Existing frontend and backend code.
- Installed dependencies and versions.
- Existing database configuration.
- Existing design components and styling.
- Any working functionality that must be preserved.

Do NOT overwrite or delete existing work without asking.

- If the workspace is **empty**, proceed with the proposed monorepo structure.
- If a project **already exists**, adapt the structure to it and explain your changes.

After inspection, produce:
1. A short description of the current project structure.
2. A list of anything missing or needing correction.
3. The Phase 0 plan (files to create/modify + verification steps).

**Do not write code until the human approves the plan.**

---

## PHASES

After each phase, **stop and wait for human approval** before proceeding.

### PHASE 0 — Repository Baseline
- Inspect workspace (Step 0 above).
- Create monorepo folder structure.
- Commit `.github/copilot-instructions.md` and this prompt file.
- `README.md` with setup commands.
- `docker-compose.yml` for local PostgreSQL.
- `docs/assumptions.md` with the assumption log.
- Do NOT implement business logic yet.

**CHECKPOINT 0**
- `docker compose up -d` starts PostgreSQL.
- Folder tree matches the approved structure.
- `.github/` files exist and are committed.
- `docs/assumptions.md` exists.

---

### PHASE 1 — Auth, Users, Departments
- Backend: `authentication`, `users`, `departments` modules.
- Password hashing (bcrypt/argon2). JWT with short expiry. Session revocation.
- Frontend: login page, user menu, admin department catalogue screen.
- Seed script with clearly labelled `SAMPLE — ` placeholder departments and users for each of the five roles.
- `docs/assumptions.md` updated with the "no official RRA department list provided yet" assumption.

**CHECKPOINT 1**
- Login works for all five roles.
- Department dropdown loads sample data.
- Unauthorized access to admin endpoints returns 403.
- `pytest` passes for auth and department modules.

---

### PHASE 2 — Case Registration, Source, Assignment
- Backend: `cases`, `assignments` modules.
- Frontend multi-step registration form:
  1. Basic Info.
  2. Source selection (External vs. Internal) with conditional fields.
  3. Tax details.
  4. Assignment (searchable Legal Officer + Supervisor dropdowns).
  5. Documents upload (behind the `StorageBackend` interface — local filesystem in dev).
  6. Review & Submit.
- Case source and Type of Request are separate fields (enforced in schema and UI).
- Registering user is stored separately from assigned officer.

**CHECKPOINT 2**
- Register the fictional sample case (`SAMPLE COMPANY LTD`, TIN `000000000`, ref `UMG-SAMPLE-001`) end-to-end.
- Verify `cases`, `case_source`, `submitter`, `case_assignment` tables in PostgreSQL.
- Verify the assigned officer and the registering user are different fields.
- Verify no real taxpayer data appears anywhere in the code or database.

---

### PHASE 3 — Five Role-Based Dashboards
- Frontend: distinct dashboards for Assigned Staff, Supervisor, Director, Commissioner, Commissioner General.
- Backend: dashboard queries filtered by role and assignment.
- Each dashboard shows only the sections defined for that role.

**CHECKPOINT 3**
- Log in as each role.
- Verify only relevant cases appear.
- Verify dashboard counts match the database.
- Attempt to query another role's dashboard endpoint directly — must return 403.

---

### PHASE 4 — Legal Opinion Workspace
- Backend: `legal_opinions` module with append-only versioning.
- Frontend structured workspace with sections:
  - Opinion Info (reference, related case, title, author, supervisor, dates, version, status).
  - Background & Facts (narrative, events/dates, transactions, evidence, missing info, facts to verify).
  - Legal Questions (multiple, add/edit/reorder/mark answered).
  - Applicable Legal Framework (laws, articles, amendments, judgments, prior decisions, prior interpretations — linkable to repository records).
  - Legal Analysis & Reasoning (what the law says, how it applies, conditions, supporting/conflicting evidence, competing interpretations, arguments, risks).
  - Conclusion & Recommendation (findings, answers per question, conclusion, recommended action, conditions).
  - Attachments & References.
  - Version History (append-only).
  - Review Comments (threaded, section-referenced).
- Officer can save a draft without submitting.

**CHECKPOINT 4**
- Draft an opinion → edit → save → open Version History.
- Both versions appear; earlier version is not overwritten.
- A comment can be added and resolved.
- Draft can be saved without triggering the workflow.

---

### PHASE 5 — Review & Approval Workflow
- Backend: `workflow` module enforcing the five-stage sequence server-side.
- Frontend: Review & Approvals tab with comment threads, Return for Correction, Sign & Forward.
- Return for Correction preserves case reference and full approval history.
- Signing in the prototype is explicitly labelled "Prototype signature — not a legally valid e-signature."

**CHECKPOINT 5**
- Walk a case through all five levels.
- Attempting to skip a stage via direct API call returns 400/403.
- Returning a case sends it back to Assigned Staff and preserves prior history.
- All prior document versions remain accessible.

---

### PHASE 6 — Documents & Legal Repository
- Backend: `documents`, `legal_research` modules.
- `StorageBackend` interface used; local filesystem in dev; R2 adapter stubbed but not wired.
- Frontend: categorized document management (Original Request, Supporting Docs, Internal Correspondence, Legal Research, Draft Opinion, Reviewed Opinion, Final Approved Opinion, Draft Response, Final Signed Response, External Feedback, Other).
- Repository search with permission-aware results.

**CHECKPOINT 6**
- Upload a document in every category.
- A user without permission cannot download a confidential document (403).
- Search results never leak snippets from documents the user cannot access.

---

### PHASE 7 — Final Correspondence & External Feedback
- Backend: `correspondence`, `feedback` modules.
- Frontend: Final Correspondence tab (response prep + outgoing correspondence record), External Feedback form.
- Internal cases produce only an internal memo — enforced.
- External cases require both the internal memo and the external letter — enforced.
- Uploaded final signed documents are preserved (append-only).

**CHECKPOINT 7**
- Upload a sample signed PDF and link it to a case.
- Record external feedback.
- Feedback does NOT auto-reopen or auto-close the case; a follow-up decision is required from an authorized user.

---

### PHASE 8 — Audit, Notifications, Reports
- Backend: `audit`, `notifications`, `reports` modules.
- Frontend: Case History tab (append-only timeline), Notification Center.
- Notifications never include confidential details for unauthorized users.

**CHECKPOINT 8**
- Every action from Checkpoints 1–7 appears in the audit trail with actor, timestamp, action.
- Attempting to edit or delete an audit record returns 403.

---

### PHASE 9 — Security Hardening & Testing
- Full Playwright suite for critical workflows.
- Pytest coverage report.
- RBAC matrix verified endpoint by endpoint.
- No secrets in Git (`git secrets --scan` or equivalent).
- Security checklist in `docs/security.md` reviewed.

**CHECKPOINT 9**
- All tests pass.
- No endpoint returns data the current user is not authorized to see.
- Security checklist reviewed and signed off by the human.

---

## STOP RULE

After each checkpoint, stop. Do not proceed until the human explicitly confirms the checkpoint passed. If a checkpoint fails, fix only the failing module, show the diff and passing test, and re-run the checkpoint.

---

## WHAT TO DO WHEN UNSURE

- Use `SAMPLE — REPLACE WITH OFFICIAL DATA` placeholders.
- Record the assumption in `docs/assumptions.md`.
- Flag it clearly in your response.
- Never invent official RRA departments, staff, or legal citations.
