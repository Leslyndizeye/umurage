import { expect, test } from "@playwright/test";
import { mockAuthenticatedSession } from "./auth-fixtures";

const user = { id: "00000000-0000-0000-0000-000000000001", email: "jean.niyonzima@umurage.test", full_name: "Jean Claude Niyonzima", role: "ASSIGNED_STAFF", department_id: null, is_active: true, is_sample: true };
const id = "00000000-0000-0000-0000-000000000090";
const assignedOfficer = { id: "00000000-0000-0000-0000-000000000020", full_name: "Aline Uwimana", role: "ASSIGNED_STAFF", department_id: null };
const assignedSupervisor = { id: "00000000-0000-0000-0000-000000000021", full_name: "Claudine Mukamana", role: "SUPERVISOR", department_id: null };
const categories = [
  { code: "LEGAL_ADVICE", name: "Legal Advice and Interpretation", is_other: false, verification_status: "PROPOSED_TAXONOMY" },
  { code: "OTHER", name: "Other Legal Matter", is_other: true, verification_status: "PROPOSED_TAXONOMY" },
];
const catalogue = {
  legal_work_categories: categories,
  request_types: [
    { code: "LEGAL_ADVICE_FORMAL_LEGAL_OPINION", category_code: "LEGAL_ADVICE", name: "Formal Legal Opinion", is_other: false },
    { code: "OTHER_OTHER_LEGAL_MATTER", category_code: "OTHER", name: "Other Legal Matter", is_other: true },
  ],
  tax_regimes: [{ code: "DOMESTIC", name: "Domestic taxes", tax_types: [{ code: "DOMESTIC_VALUE_ADDED_TAX_VAT", name: "Value Added Tax (VAT)" }] }],
  tax_types: [{ code: "DOMESTIC_VALUE_ADDED_TAX_VAT", regime_code: "DOMESTIC", name: "Value Added Tax (VAT)" }],
  tax_topics: [],
  departments: [],
  organizational_units: [],
  catalogue_notice: "Organisational names are a provisional public-reference catalogue awaiting confirmation against RRA's current internal directory. Legal-work categories are a proposed UMURAGE taxonomy.",
};
const emptyRecord = {
  id, reference: null, status: "DRAFT", workflow_stage: null as string | null, registration_step: 0, version: 1, source: "EXTERNAL", submitter_type: "INDIVIDUAL", submitter_name: "Chantal Mukamana", contact_person: null,
  email: "chantal.mukamana@umurage.test", telephone: null, address: null, identification_reference: null, requesting_department_id: null,
  requesting_officer: null, requesting_officer_position: null, requesting_officer_email: null, requesting_officer_telephone: null, contact_person_position: null, officer_contact: null, internal_reference: null, request_type: "Formal Legal Opinion", title: "VAT input credit interpretation",
  description: "A fictional Rwandan tax matter used only by the UI test suite.", legal_question: "How does the VAT rule apply to the input credit?", received_date: "2026-11-30", received_channel: "EMAIL", due_date: null,
  tax_type: null, tax_topic: null, tax_period: null, financial_year: null, amount_in_dispute: null, currency: "RWF", tax_context: null,
  requesting_party_name: "Chantal Mukamana", division_id: null, legal_work_category_code: "LEGAL_ADVICE", request_type_code: "LEGAL_ADVICE_FORMAL_LEGAL_OPINION",
  other_request_explanation: null, background_facts: "A fictional case for the UI test suite.", additional_legal_questions: [], requested_assistance: null,
  expected_deliverable: null, previous_actions: null, incoming_reference: null, affected_parties: [], tax_related: false, tax_regime_code: null, tax_type_codes: [], tax_periods: [],
  transaction_reference: null, disputed_principal: null, disputed_penalties: null, disputed_interest: null, priority: "ROUTINE", priority_reason: null,
  statutory_deadline: null, deadline_basis: null, triggering_event_date: null, deadline_verified_by: null, hearing_date: null, internal_target_date: null,
  confidentiality: "INTERNAL", privilege_reviewed: false, legal_privileged: false, continuation_of_case_id: null, other_related_case_references: [],
  court_name: null, court_case_reference: null, litigation_stage: null, contract_counterparty: null, contract_value: null, contract_version: null,
  draft_instrument_name: null, draft_instrument_version: null, proposed_change_purpose: null, proposed_effective_date: null, tax_decision_date: null, objection_received_date: null,
  correspondence: [], registrar_id: user.id, assigned_officer_id: null, supervisor_id: null, created_at: "2026-11-30T00:00:00Z", updated_at: "2026-11-30T00:00:00Z",
  submitted_at: null, assigned_officer_name: null as string | null, legal_sources: [], attachments: [], document_links: [], activities: [],
};

test("registers through assignment Step 5, reviews both assignees, and submits", async ({ page }) => {
  let saved = { ...emptyRecord, activities: [] as { id: string; actor_id: string; event_type: string; details: Record<string, string>; created_at: string }[], attachments: [] as { id: string; original_filename: string; content_type: string; size_bytes: number; description: string | null; document_category: string; document_date: string | null; source_party: string | null; version_number: number; extraction_status: "PENDING" | "COMPLETED" | "FAILED"; extraction_method: string | null; extraction_error: string | null; extraction_attempted_at: string | null; created_at: string }[], document_links: [] as { id: string; title: string; url: string; description: string | null; added_by_id: string; created_at: string }[], status: "DRAFT" as string, reference: null as string | null, submitted_at: null as string | null };
  let draftCreateCount = 0;
  let submitRequestCount = 0;
  let registeredStatus = "";
  let registeredStage = "";
  let registeredActivityType = "";
  await mockAuthenticatedSession(page, user);
  await page.route("**/api/cases/catalogues", (route) => route.fulfill({ json: catalogue }));
  await page.route("**/api/cases/assignees", (route) => route.fulfill({ json: [assignedOfficer, assignedSupervisor] }));
  await page.route(/\/api\/cases(?:\/.*)?$/, async (route) => {
    const request = route.request();
    const url = request.url();
    if (url.endsWith("/catalogues") || url.endsWith("/assignees")) return route.fallback();
    if (request.method() === "POST") {
      if (url.endsWith("/submit")) {
        submitRequestCount += 1;
        saved = { ...saved, status: "ASSIGNED", workflow_stage: "ASSIGNED_STAFF", assigned_officer_name: assignedOfficer.full_name, reference: "UM-20261130-AB12CD34", submitted_at: "2026-11-30T00:00:00Z", activities: [{ id: "activity-1", actor_id: user.id, event_type: "CASE_REGISTERED", details: { assigned_officer_id: assignedOfficer.id, assigned_officer_name: assignedOfficer.full_name, supervisor_id: assignedSupervisor.id, supervisor_name: assignedSupervisor.full_name }, created_at: "2026-11-30T00:00:00Z" }] };
        registeredStatus = saved.status;
        registeredStage = saved.workflow_stage ?? "";
        registeredActivityType = saved.activities[0]?.event_type ?? "";
        return route.fulfill({ json: saved });
      }
      if (url.endsWith("/documents/bulk")) {
        saved = { ...saved, attachments: ["supporting-note.txt", "supporting-evidence.txt"].map((name, index) => ({ id: `document-${index + 1}`, original_filename: name, content_type: "text/plain", size_bytes: 7, description: "", document_category: "OTHER", document_date: null, source_party: null, version_number: 1, extraction_status: "COMPLETED" as const, extraction_method: "plain_text", extraction_error: null, extraction_attempted_at: "2026-11-30T00:00:00Z", created_at: "2026-11-30T00:00:00Z" })) };
        return route.fulfill({ json: saved });
      }
      if (url.endsWith("/document-links")) {
        saved = { ...saved, document_links: [{ id: "document-link-1", ...request.postDataJSON(), added_by_id: user.id, created_at: "2026-11-30T00:00:00Z" }] };
        return route.fulfill({ status: 201, json: saved });
      }
      const body = request.postDataJSON();
      if (url.endsWith("/api/cases")) {
        draftCreateCount += 1;
        expect(typeof body.request_type).toBe("string");
        expect(typeof body.title).toBe("string");
      }
      saved = { ...saved, ...body };
      return route.fulfill({ status: 201, json: saved });
    }
    if (request.method() === "GET" && url.endsWith(`/api/cases/${id}`)) return route.fulfill({ json: saved });
    if (request.method() === "PATCH") {
      const body = request.postDataJSON(); saved = { ...saved, ...body };
      return route.fulfill({ json: saved });
    }
    return route.fulfill({ json: [] });
  });

  await page.goto("/cases/new");
  expect(page.url()).toContain("/cases/new");
  await expect(page.getByRole("heading", { name: "Register a new case" })).toBeVisible();
  await page.getByLabel("Date received").fill("2026-11-30");
  await page.getByLabel("How was the request received?").selectOption("EMAIL");
  await page.getByRole("button", { name: /Continue|Saving and continuing/i }).click();
  await expect(page.locator(".case-form-content h3")).toHaveText("Who sent this request?");
  await page.getByLabel("Party type").selectOption("INDIVIDUAL");
  await page.getByLabel("Requesting party name").fill("Chantal Mukamana");
  await page.getByLabel("Email", { exact: true }).fill("chantal.mukamana@umurage.test");
  await page.getByRole("button", { name: /Continue|Saving and continuing/i }).click();
  await expect(page.locator(".case-form-content h3")).toHaveText("What exactly do you want the Legal Department to do for you?");
  await page.getByLabel("Main type of legal help").click();
  await page.getByRole("option", { name: "Formal Legal Opinion" }).click();
  await page.getByRole("button", { name: /Continue|Saving and continuing/i }).click();
  await expect(page.locator(".case-form-content h3")).toHaveText("Tell us about the matter");
  await page.getByLabel("Case title").fill("VAT input credit interpretation");
  await page.getByLabel("Background and facts").fill("A fictional case for the UI test suite.");
  await page.getByLabel("Main legal question").fill("How does the VAT rule apply to the input credit?");
  const files = page.locator("#case-field-files");
  await files.setInputFiles({ name: "invalid.exe", mimeType: "application/x-msdownload", buffer: Buffer.from("local test file") });
  await expect(files).toHaveAttribute("aria-invalid", "true");
  await expect(page.locator("#case-error-files")).toHaveText(/Choose a PDF, DOCX, JPG, PNG or TXT file/);
  await files.setInputFiles([{ name: "supporting-note.txt", mimeType: "text/plain", buffer: Buffer.from("Rwandan tax matter local test") }, { name: "supporting-evidence.txt", mimeType: "text/plain", buffer: Buffer.from("Supporting evidence for local testing") }]);
  await expect(files).toHaveAttribute("aria-invalid", "false");
  await expect(page.locator("#case-error-files")).toHaveCount(0);
  await page.getByRole("button", { name: /Upload 2 document/ }).click();
  await expect(page.getByText("supporting-note.txt")).toBeVisible();
  await expect(page.getByText("supporting-evidence.txt")).toBeVisible();
  await page.getByLabel("Supporting link (URL)").fill("https://www.rra.gov.rw/legal-reference");
  await page.getByRole("button", { name: "Add link" }).click();
  await expect(page.getByRole("link", { name: /www\.rra\.gov\.rw/ })).toHaveAttribute("href", "https://www.rra.gov.rw/legal-reference");
  const libraryInfo = page.getByRole("heading", { name: "Looking for applicable laws or articles?" }).locator("..");
  await expect(libraryInfo).toHaveCount(1);
  await expect(page.getByText("Legal Sources", { exact: true })).toHaveCount(0);
  await expect(page.getByPlaceholder(/Search the Legal Library/i)).toHaveCount(0);
  const libraryLink = page.getByRole("link", { name: /Open Legal Library/ });
  await expect(libraryLink).toHaveAttribute("href", "/legal-library");
  await expect(libraryLink).toHaveAttribute("target", "_blank");
  await libraryInfo.screenshot({ path: "test-results/step4-legal-library-info.png" });
  await page.context().route("**/api/auth/refresh", (route) => route.fulfill({ status: 200, json: { access_token: "sample-access-token", token_type: "bearer", expires_in: 900 } }));
  await page.context().route("**/api/auth/me", (route) => route.fulfill({ json: user }));
  const [libraryPage] = await Promise.all([page.waitForEvent("popup"), libraryLink.click()]);
  await expect(libraryPage).toHaveURL(/\/legal-library$/);
  await expect(page).not.toHaveURL(/\/legal-library$/);
  await expect(page.getByLabel("Case title")).toHaveValue("VAT input credit interpretation");
  await libraryPage.close();
  await page.getByRole("button", { name: /Continue|Saving and continuing/i }).click();
  await expect(page.locator(".case-form-content h3")).toHaveText("Who will handle this case?");
  await page.getByLabel("Legal Officer").click();
  const officerOption = page.getByRole("option", { name: assignedOfficer.full_name });
  await expect(officerOption).toBeVisible();
  await officerOption.click();
  await page.getByLabel("Supervising Officer").click();
  const supervisorOption = page.getByRole("option", { name: assignedSupervisor.full_name });
  await expect(supervisorOption).toBeVisible();
  await supervisorOption.click();
  await expect(page.getByText(assignedOfficer.full_name).last()).toBeVisible();
  await expect(page.getByText(assignedSupervisor.full_name).last()).toBeVisible();
  await expect(page.getByText("Case Registrar").locator("..")).toContainText(user.full_name);
  await expect(page.getByText("Case Registrar").locator("..")).not.toContainText(assignedOfficer.full_name);
  await page.screenshot({ path: "test-results/step5-case-registration.png", fullPage: true });
  await page.getByRole("button", { name: "Register case" }).click();
  await expect(page).toHaveURL(new RegExp(`/cases/${id}$`), { timeout: 15000 });
  expect(draftCreateCount).toBe(1);
  expect(submitRequestCount).toBe(1);
  expect(saved.assigned_officer_id).toBe(assignedOfficer.id);
  expect(saved.supervisor_id).toBe(assignedSupervisor.id);
  expect(saved.registrar_id).toBe(user.id);
  expect(registeredStatus).toBe("ASSIGNED");
  expect(registeredStage).toBe("ASSIGNED_STAFF");
  expect(registeredActivityType).toBe("CASE_REGISTERED");
  await expect(page.getByText("UM-20261130-AB12CD34")).toBeVisible();
  await expect(page.getByText(`Assigned to: ${assignedOfficer.full_name}`)).toBeVisible();
  await expect(page.getByText("Initial assignment")).toBeVisible();
  await expect(page.getByText(new RegExp(`Legal Officer: ${assignedOfficer.full_name} · Supervising Officer: ${assignedSupervisor.full_name}`))).toBeVisible();
  await expect(page.getByText(assignedOfficer.full_name).last()).toBeVisible();
  await expect(page.getByText(assignedSupervisor.full_name).last()).toBeVisible();
});

test("admin case deletion requires confirmation and uses the admin endpoint", async ({ page }) => {
  const adminUser = { ...user, id: "00000000-0000-0000-0000-000000000002", email: "admin@example.test", full_name: "SAMPLE Admin", role: "ADMIN" };
  let deleteRequests = 0;
  await mockAuthenticatedSession(page, adminUser);
  await page.setViewportSize({ width: 1366, height: 768 });
  await page.route("**/api/cases/catalogues", (route) => route.fulfill({ json: catalogue }));
  await page.route(/\/api\/cases(?:\?.*)?$/, (route) => route.fulfill({
    json: [{
      id: "00000000-0000-0000-0000-000000000091",
      reference: null,
      title: "",
      status: "DRAFT",
      source: "EXTERNAL",
      registration_step: 4,
      registrar_name: "SAMPLE Case Owner",
      updated_at: "2026-12-02T09:00:00Z",
    }, {
      id: "00000000-0000-0000-0000-000000000092",
      reference: "UMG-SAMPLE-DELETE-002",
      title: "SAMPLE assigned case",
      status: "ASSIGNED",
      source: "EXTERNAL",
      registration_step: 4,
      registrar_name: "SAMPLE — Aline Uwimana",
      assigned_officer_name: "SAMPLE — Aline Uwimana",
      updated_at: "2026-12-02T09:00:00Z",
    }],
  }));
  await page.route("**/api/admin/cases/**", async (route) => {
    if (route.request().method() === "DELETE") {
      deleteRequests += 1;
      return route.fulfill({ status: 204, body: "" });
    }
    return route.fallback();
  });

  await page.goto("/cases");
  await expect(page.getByRole("heading", { name: "All Cases" })).toBeVisible();
  const assignedBadge = page.getByText("Assigned", { exact: true });
  await expect(assignedBadge).toHaveClass(/whitespace-nowrap/);
  await expect(page.getByText(/Assigned to:/)).toHaveCount(0);
  const deleteButton = page.getByRole("button", { name: "Delete case Untitled draft" });
  const deleteButtonFits = await deleteButton.evaluate((button) => {
    const wrapper = button.closest(".cases-table-wrap");
    if (!wrapper) return false;
    const buttonBounds = button.getBoundingClientRect();
    const wrapperBounds = wrapper.getBoundingClientRect();
    return buttonBounds.left >= wrapperBounds.left && buttonBounds.right <= wrapperBounds.right;
  });
  expect(deleteButtonFits).toBe(true);
  await deleteButton.click();
  const dialog = page.getByRole("dialog", { name: "Delete Case Record" });
  await expect(dialog).toContainText("Are you sure you want to permanently delete draft “Untitled draft”?");
  await dialog.getByRole("button", { name: "Cancel" }).click();
  await expect(dialog).toHaveCount(0);
  expect(deleteRequests).toBe(0);

  await page.getByRole("button", { name: "Delete case Untitled draft" }).click();
  await page.getByRole("dialog", { name: "Delete Case Record" }).getByRole("button", { name: "Yes, delete permanently" }).click();
  await expect(page.getByText("Case Untitled draft was permanently deleted.")).toBeVisible();
  await expect(page.getByText("Untitled draft", { exact: true })).toHaveCount(0);
  expect(deleteRequests).toBe(1);
});

test("case registration shows inline errors, focuses the first invalid field, and clears corrected values", async ({ page }) => {
  await mockAuthenticatedSession(page, user);
  await page.route("**/api/cases/catalogues", (route) => route.fulfill({ json: catalogue }));
  await page.route("**/api/cases/assignees", (route) => route.fulfill({ json: [] }));
  let savedRecord = { ...emptyRecord };
  await page.route(/\/api\/cases(?:\/.*)?$/, (route) => {
    const url = route.request().url();
    if (url.endsWith("/catalogues") || url.endsWith("/assignees")) return route.fallback();
    if (route.request().method() === "POST") return route.fulfill({ status: 201, json: savedRecord });
    if (route.request().method() === "PATCH") {
      savedRecord = { ...savedRecord, ...route.request().postDataJSON() };
      return route.fulfill({ json: savedRecord });
    }
    return route.fulfill({ json: [] });
  });

  await page.goto("/cases/new");
  await page.getByRole("button", { name: /Continue|Saving and continuing/i }).click();
  await expect(page.locator("#case-field-received_date-error")).toHaveText("Select the date Legal received this request.");
  await expect(page.locator("#case-error-received_channel")).toHaveText("Select how the request arrived.");
  await page.getByLabel("Date received").fill("2026-11-30");
  await page.getByLabel("How was the request received?").selectOption("EMAIL");
  await expect(page.locator(".case-form-content h3")).toHaveText("Case information");
  await page.getByRole("button", { name: /Continue|Saving and continuing/i }).click();
  await expect(page.locator(".case-form-content h3")).toHaveText("Who sent this request?");
  await page.getByLabel("Party type").selectOption("INDIVIDUAL");
  await page.getByLabel("Requesting party name").fill("Chantal Mukamana");
  await page.getByLabel("Email", { exact: true }).fill("not-an-email");
  await page.getByLabel("Telephone", { exact: true }).fill("123");
  await page.getByRole("button", { name: /Continue|Saving and continuing/i }).click();
  await expect(page.locator("#case-field-email-error")).toHaveText("Enter a valid email address.");
  await expect(page.locator("#case-field-telephone-error")).toHaveText("Enter a valid telephone number.");
  await page.locator("#case-field-email").fill("chantal.mukamana@umurage.test");
  await page.locator("#case-field-telephone").fill("+250 788 000 000");
  await page.getByRole("button", { name: /Continue|Saving and continuing/i }).click();
  await expect(page.locator(".case-form-content h3")).toHaveText("What exactly do you want the Legal Department to do for you?");
  await page.getByLabel("Main type of legal help").click();
  await page.getByRole("option", { name: "Formal Legal Opinion" }).click();
  await page.getByRole("button", { name: /Continue|Saving and continuing/i }).click();
  await expect(page.locator(".case-form-content h3")).toHaveText("Tell us about the matter");
  const title = page.getByLabel("Case title");
  const background = page.getByLabel("Background and facts");
  await expect(title).toHaveAttribute("aria-invalid", "false");
  await expect(page.getByText("Enter a case title.", { exact: true })).toHaveCount(0);
  await page.getByRole("button", { name: "+ Add affected party" }).click();
  await page.getByRole("button", { name: /Continue|Saving and continuing/i }).click();
  await expect(title).toHaveAttribute("aria-invalid", "true");
  await expect(title).toHaveAttribute("aria-describedby", "case-field-title-error");
  await expect(page.locator("#case-field-title-error")).toHaveText(/Enter a case title\./);
  await expect(page.locator("#case-field-background_facts-error")).toHaveText(/Please enter at least 10 characters\./);
  await expect(page.locator("#case-field-legal_question-error")).toHaveText(/Please enter at least 10 characters\./);
  await expect(page.locator('[id="case-field-affected_parties.0.name-error"]')).toHaveText(/Enter the affected party's full name\./);
  await expect(title).toBeFocused();

  await title.fill("A clear case title");
  await background.fill("A complete set of factual details.");
  await page.getByLabel("Main legal question").fill("How does the applicable law apply?");
  await page.getByLabel("Full name / organisation name").fill("Eric Ndayisaba");
  await page.getByLabel("Case title").focus();
  await expect(page.locator("#case-field-email-error")).toHaveCount(0);
  await expect(page.locator("#case-field-telephone-error")).toHaveCount(0);
  await page.getByRole("button", { name: /Previous/ }).click();
  await expect(page.locator(".case-form-content h3")).toHaveText("What exactly do you want the Legal Department to do for you?");
});

test("case workspace shows recorded workflow progress and requires a reason to return for correction", async ({ page }) => {
  const supervisor = { ...assignedSupervisor };
  const reviewer = { ...user, id: supervisor.id, role: "SUPERVISOR" };
  let record = {
    ...emptyRecord,
    status: "UNDER_REVIEW",
    workflow_stage: "SUPERVISOR",
    reference: "UMG-SAMPLE-090",
    assigned_officer_id: assignedOfficer.id,
    supervisor_id: supervisor.id,
    registrar_id: user.id,
    version: 2,
  };
  const opinion = { id: "opinion-1", case_id: id, version_number: 1, body: "SAMPLE — A fictional Legal Opinion for workflow testing.", created_by_id: assignedOfficer.id, created_at: "2026-11-30T00:00:00Z" };
  const reviews: { id: string; stage: string; action: string; actor_id: string; opinion_version_id: string | null; comment: string | null; created_at: string }[] = [{ id: "review-submit", stage: "ASSIGNED_STAFF", action: "SUBMIT", actor_id: assignedOfficer.id, opinion_version_id: opinion.id, comment: null, created_at: "2026-11-30T01:00:00Z" }];
  let returnReason = "";

  await mockAuthenticatedSession(page, reviewer);
  await page.route(/\/api\/cases(?:\/.*)?$/, async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    if (url.pathname.endsWith(`/api/cases/${id}/opinion`) && request.method() === "GET") return route.fulfill({ json: [opinion] });
    if (url.pathname.endsWith(`/api/cases/${id}/reviews`)) return route.fulfill({ json: reviews });
    if (url.pathname.endsWith(`/api/cases/${id}/approval-action`) && request.method() === "POST") {
      returnReason = request.postDataJSON().comment;
      record = { ...record, status: "RETURNED_FOR_CORRECTION", workflow_stage: "ASSIGNED_STAFF", version: record.version + 1 };
      reviews.push({ id: "review-return", stage: "SUPERVISOR", action: "RETURN_FOR_CORRECTION", actor_id: supervisor.id, opinion_version_id: opinion.id, comment: returnReason, created_at: "2026-11-30T02:00:00Z" });
      return route.fulfill({ json: record });
    }
    if (url.pathname.endsWith(`/api/cases/${id}`) && request.method() === "GET") return route.fulfill({ json: record });
    return route.fulfill({ json: [] });
  });

  await page.goto(`/cases/${id}`);
  await expect(page.getByText("Under Review", { exact: true }).first()).toBeVisible();
  await expect(page.getByRole("list", { name: "Five-stage workflow progress" }).getByText("Completed")).toBeVisible();
  await expect(page.getByRole("list", { name: "Five-stage workflow progress" }).getByText("Current stage")).toBeVisible();
  await expect(page.getByRole("list", { name: "Five-stage workflow progress" }).locator("li")).toHaveCount(5);
  await expect(page.getByRole("heading", { name: "Find similar cases" })).toHaveCount(0);
  await expect(page.getByText("Earlier cases")).toHaveCount(0);
  const tablist = page.getByRole("tablist", { name: "Case workspace sections" });
  await expect(tablist.getByRole("tab")).toHaveCount(5);
  const panel = page.getByRole("tabpanel");
  await expect(panel.getByRole("heading", { name: "Case details" })).toBeVisible();
  await expect(panel.getByRole("heading", { name: "Documents" })).toHaveCount(0);

  await tablist.getByRole("tab", { name: "Documents" }).click();
  await expect(page).toHaveURL(/#case-documents$/);
  await expect(panel.getByRole("heading", { name: "Documents" })).toBeVisible();
  await expect(panel.getByRole("heading", { name: "Case details" })).toHaveCount(0);
  await tablist.getByRole("tab", { name: "Legal research" }).click();
  await expect(panel.getByRole("heading", { name: "Search the Legal Library" })).toBeVisible();
  await expect(panel.getByRole("heading", { name: "Find similar cases" })).toHaveCount(0);
  await tablist.getByRole("tab", { name: "Review history" }).click();
  await expect(panel.getByRole("heading", { name: "Review history" })).toBeVisible();
  await expect(panel.getByRole("heading", { name: "Legal Opinion workspace" })).toHaveCount(0);
  await tablist.getByRole("tab", { name: "Decision draft" }).click();
  await expect(panel.getByRole("heading", { name: "Legal Opinion workspace" })).toBeVisible();

  await page.getByRole("button", { name: "Return for correction" }).click();
  const dialog = page.getByRole("dialog", { name: "Return for correction" });
  const confirm = dialog.getByRole("button", { name: "Confirm return" });
  await expect(confirm).toBeDisabled();
  await dialog.getByLabel("Reason").fill("SAMPLE — Please clarify the fictional statutory analysis.");
  await expect(confirm).toBeEnabled();
  await confirm.click();

  await expect(page.getByRole("heading", { name: "Returned for Correction" })).toBeVisible();
  await expect(page.getByRole("list", { name: "Five-stage workflow progress" }).getByText("Returned for Correction")).toBeVisible();
  expect(returnReason).toBe("SAMPLE — Please clarify the fictional statutory analysis.");
});

test("Legal Officer must write a conclusion and structured opinion is saved before submission", async ({ page }) => {
  const assignedCase = { ...emptyRecord, status: "ASSIGNED", workflow_stage: "ASSIGNED_STAFF", assigned_officer_id: user.id, supervisor_id: assignedSupervisor.id, reference: "UMG-SAMPLE-091", version: 2 };
  let versions: { id: string; case_id: string; version_number: number; body: string; sections: Record<string, string>; created_by_id: string; created_at: string }[] = [];
  let submittedBody: Record<string, string> = {};
  await mockAuthenticatedSession(page, user);
  await page.route(/\/api\/cases(?:\/.*)?$/, async (route) => {
    const request = route.request();
    const url = new URL(request.url());
    if (url.pathname === `/api/cases/${id}/opinion` && request.method() === "GET") return route.fulfill({ json: versions });
    if (url.pathname === `/api/cases/${id}/reviews`) return route.fulfill({ json: [] });
    if (url.pathname === `/api/cases/${id}` && request.method() === "GET") return route.fulfill({ json: assignedCase });
    if (url.pathname === `/api/cases/${id}/opinion` && request.method() === "PUT") {
      submittedBody = request.postDataJSON();
      const sections = submittedBody as Record<string, string>;
      const version = { id: `opinion-${versions.length + 1}`, case_id: id, version_number: versions.length + 1, body: Object.entries(sections).map(([key, value]) => `${key}: ${value}`).join("\n\n"), sections, created_by_id: user.id, created_at: "2026-12-01T00:00:00Z" };
      versions = [...versions, version];
      return route.fulfill({ json: version });
    }
    if (url.pathname === `/api/cases/${id}/opinion/submit` && request.method() === "POST") return route.fulfill({ json: { ...assignedCase, status: "UNDER_REVIEW", workflow_stage: "SUPERVISOR", version: 3 } });
    return route.fulfill({ json: [] });
  });

  await page.goto(`/cases/${id}`);
  const tablist = page.getByRole("tablist", { name: "Case workspace sections" });
  await tablist.getByRole("tab", { name: "Decision draft" }).click();
  const panel = page.getByRole("tabpanel");
  await expect(panel.getByRole("heading", { name: "Original Main Legal Question" })).toBeVisible();
  await expect(panel.getByText(assignedCase.legal_question)).toBeVisible();
  const conclusion = panel.getByLabel(/3\. Legal Conclusion and Answer/);
  const submit = panel.getByRole("button", { name: "Submit to Supervisor" });
  await expect(submit).toBeDisabled();
  await panel.getByLabel("1. Applicable Legal Framework").fill("SAMPLE law and article.");
  await expect(submit).toBeDisabled();
  await conclusion.fill("SAMPLE — The requested treatment is permitted under the applicable provision.");
  await expect(submit).toBeEnabled();
  await submit.click();
  await expect(page.getByText("Legal Opinion submitted to the Supervisor.")).toBeVisible();
  expect(submittedBody.legal_framework).toBe("SAMPLE law and article.");
  expect(submittedBody.conclusion).toContain("The requested treatment is permitted");
});
