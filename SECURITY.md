# Security Policy

## Reporting a Vulnerability

If you discover a security vulnerability in **KARMA AI**, please report it responsibly by opening a private security advisory on GitHub (`nirmalya-ghosh/KARMA-AI`) or emailing `nirmalyaghosh2127@gmail.com` with:

- A clear description of the vulnerability and potential impact
- Steps to reproduce or proof-of-concept
- Affected endpoints, components, or files

Please do **not** open public issues for unpatched security vulnerabilities.

## Security Architecture Highlights

1. **Tenant & Role Isolation:** All organization-scoped records in PostgreSQL are enforced with Row Level Security (RLS) and server-side RBAC checks.
2. **Private Evidence Storage:** Worker audio, images, and documents are stored in private buckets and accessed exclusively through short-lived signed URLs (`SIGNED_URL_TTL_SECONDS`).
3. **Server-Side Secrets:** `SUPABASE_SERVICE_ROLE_KEY`, database credentials, and AI provider keys remain strictly server-side.
4. **Prompt Injection & Untrusted Document Defenses:** Uploaded documents, OCR text, and speech transcripts are treated as untrusted data. Only schema-validated structured proposals and allowlisted workflow commands are accepted.
5. **No Arbitrary Code Execution:** Protocol validation rules and mathematical expressions execute inside a restricted, typed, deterministic rule interpreter—never `eval()` or arbitrary scripts.
6. **Authority Boundaries:** The AI is prohibited from issuing regulated professional safety, medical, engineering, legal, or financial certifications.
