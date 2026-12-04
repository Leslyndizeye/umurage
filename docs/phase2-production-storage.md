# Phase 2 production storage readiness

Case files currently use the local filesystem configured by `CASE_UPLOAD_DIR`. The default is `backend/private_uploads`, outside the frontend's public asset tree. This is a development adapter only; it has no malware scanning, encryption-at-rest guarantee, retention workflow, or multi-instance consistency.

## Production adapter plan

1. Define a storage interface around opaque keys (`put`, `open/read`, `delete`, and metadata/health checks). Keep case authorization in the API before invoking the adapter. Persist only the opaque storage key and validated metadata; never persist or return a public object URL.
2. Implement a managed object-storage adapter (for example, an organization-approved cloud object store) using workload identity and least-privilege service credentials. Use a private bucket with public access blocked, TLS-only access, and separate development/staging/production buckets.
3. Enable provider-managed encryption at rest, preferably with organization-managed keys where policy requires it. Limit key use to the service identity, rotate keys under the provider's key-management policy, and audit access to keys and objects.
4. Retrieve every object through the authenticated application endpoint. Re-check that the caller is the registrar, assigned officer, or supervisor for that case; stream the object through the API with `private, no-store` and `X-Content-Type-Options: nosniff`. Do not issue public URLs or long-lived bearer links.
5. Validate upload size at the reverse proxy/API gateway and in the application, allow only required media types, compare declared type, extension, and file signature, and store under generated opaque keys. Add malware scanning/quarantine before making a file available; failed or pending scans must not be downloadable.
6. Define and approve retention periods for cases and attachments, legal holds, deletion authorization, audit events, and backup expiry before production. Deletion must remove the object and metadata consistently and account for versioning/replication and backup lifecycle rules.
7. Add adapter contract tests and integration tests against a non-production private bucket before enabling the production adapter. Exercise denied public access, unauthorized retrieval, failed scans, retention deletion, key rotation, and recovery from partial writes.
8. Configure production access logs to omit query strings or redact the case-list `q` value, which can contain a case title or reference. Do not log request bodies or attachment contents; restrict and retain audit logs under the organization's access and retention policy.

## Current limits

Local uploads are capped by the endpoint at 10 MiB per file and 20 attachments per case, with server-generated names. Production must also impose an upstream request-body limit because multipart parsing can spool an oversized request before endpoint-level checks. Local files should remain on a private, access-controlled volume and must not be served by a static-file mount.
