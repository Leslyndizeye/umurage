import { expect, test } from "@playwright/test";
import { mockAuthenticatedSession } from "./auth-fixtures";

const documentRecord = {
  id: "library-law-1",
  title: "Illustrative Income Tax Law",
  suggested_title: null,
  instrument_number: "Illustrative Law No. 1/2026",
  year: 2026,
  document_type: "LAW",
  enacted_date: null,
  publication_date: "2026-01-10",
  effective_date: "2026-02-01",
  gazette_reference: null,
  issuing_authority: "Illustrative authority",
  language: "English",
  available_languages: ["English"],
  english_text: null,
  english_text_status: "REVIEW_REQUIRED",
  collection_category: "01_Primary_Tax_Legislation",
  legal_domain: "Tax",
  legal_status: "UNKNOWN",
  source_url: "https://example.test/source.pdf",
  original_filename: "illustrative-law.pdf",
  size_bytes: 16,
  extraction_status: "COMPLETED",
  extraction_method: "pdf_text",
  extraction_error: null,
  import_status: "PUBLISHED",
  is_archived: false,
  previous_version_id: null,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
  article_count: 1,
  articles: [{
    id: "article-45",
    document_id: "library-law-1",
    article_number: "45",
    heading: "Tax payable",
    text: "Illustrative wording for a UI test only.",
    detailed_description: "This illustrative article describes when tax is payable.",
    chapter_or_section: "Chapter IV",
    page_number: 3,
    language: "English",
    verification_status: "VERIFIED",
    is_archived: false,
    sort_order: 0,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
  }],
};

test("staff can search, open a cited article in the reader, and return to the same search", async ({ page }) => {
  test.setTimeout(60_000);
  await mockAuthenticatedSession(page, {
    id: "00000000-0000-0000-0000-000000000001",
    email: "aline.uwimana@umurage.test",
    full_name: "Aline Uwimana",
    role: "ASSIGNED_STAFF",
    department_id: null,
    is_active: true,
    is_sample: false,
  });
  await page.route("**/api/legal-library/**", (route) => {
    const url = route.request().url();
    const requestOrigin = route.request().headers().origin;
    const corsHeaders = {
      "Access-Control-Allow-Origin": requestOrigin ?? "http://127.0.0.1:3100",
      "Access-Control-Allow-Credentials": "true",
      "Access-Control-Allow-Methods": "GET, OPTIONS",
      "Access-Control-Allow-Headers": route.request().headers()["access-control-request-headers"] ?? "authorization,content-type",
    };
    if (route.request().method() === "OPTIONS") return route.fulfill({ status: 204, headers: corsHeaders });
    if (url.includes("/search")) return route.fulfill({ status: 200, headers: corsHeaders, contentType: "application/json", body: JSON.stringify({
      results: [
        { result_type: "ARTICLE", document: { ...documentRecord, articles: [] }, article: documentRecord.articles[0], excerpt: documentRecord.articles[0].text, exact_reference_match: false },
        { result_type: "DOCUMENT", document: { ...documentRecord, id: "cg-instruction", title: "Commissioner General's Instructions No 01/2017", instrument_number: "01/2017", document_type: "LAW" }, article: null, excerpt: "Instruction content", exact_reference_match: false },
      ],
      applicability_counts: { IN_FORCE: 1, AMENDED_HISTORICAL: 0, ALL_DOCUMENTS: 1 },
    }) });
    if (url.includes("/relations")) return route.fulfill({ status: 200, headers: corsHeaders, contentType: "application/json", body: "[]" });
    if (url.includes("/file")) return route.fulfill({ status: 200, headers: corsHeaders, contentType: "application/pdf", body: "%PDF-1.4\nillustrative test" });
    return route.fulfill({ status: 200, headers: corsHeaders, contentType: "application/json", body: JSON.stringify(documentRecord) });
  });

  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto("/legal-library?q=Income");
  await expect(page.getByRole("heading", { name: "Article 45 — Tax payable" })).toBeVisible();
  await expect(page.getByText("INSTRUCTION", { exact: true })).toBeVisible();
  await expect(page.getByLabel("Applicability")).toContainText("In force (1)");
  await expect(page.getByLabel("Applicability")).not.toContainText("Amended / Historical");
  await page.screenshot({ path: "screenshots/legal-library-search.png", fullPage: true });
  const articleLink = page.getByRole("link", { name: "Open article" });
  const articleHref = await articleLink.getAttribute("href");
  expect(articleHref).toContain("/legal-library/library-law-1?article=article-45");
  await page.goto(articleHref!);
  await expect(page.getByRole("heading", { name: "Illustrative Income Tax Law" })).toBeVisible();
  await expect(page.getByText("This illustrative article describes when tax is payable.")).toBeVisible();
  await expect(page.getByText("Illustrative wording for a UI test only.")).toBeVisible();
  await page.getByRole("button", { name: "Rotate document view clockwise" }).click();
  await expect(page.getByTitle("Original PDF: Illustrative Income Tax Law")).toHaveAttribute("style", /rotate\(90deg\)/);
  await expect(page.getByTitle("Original PDF: Illustrative Income Tax Law")).toBeVisible();
  await expect(page.getByRole("link", { name: "Open PDF controls" })).toHaveAttribute("target", "_blank");
  await page.screenshot({ path: "screenshots/legal-library-reader.png", fullPage: true });
  const backHref = await page.getByRole("link", { name: "Back to search" }).getAttribute("href");
  expect(backHref).toBe("/legal-library?q=Income");
  await page.goto(backHref!);
  await expect(page).toHaveURL(/\/legal-library\?q=Income/);
  await expect(page.getByLabel("Search laws and articles")).toHaveValue("Income");
});
