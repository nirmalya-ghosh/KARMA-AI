# Security Model — KARMA AI

See [threat-model.md](./threat-model.md) for the full STRIDE and AI security analysis.

## Enforcement Layers
1. **Transport & Browser Headers:** HTTPS only, strict CSP, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, explicit CORS allowlist.
2. **API Gateway (`services/api`):** Supabase JWT verification, role-based dependency guards, request size limits (`25 MB`), MIME & magic-byte upload checks, rate limiting, structured correlation IDs (`X-Correlation-ID`).
3. **Database (`supabase/migrations`):** Organization-scoped Row Level Security (RLS) on every tenant table; service-role key isolated exclusively to backend runtime.
4. **Storage:** Private buckets only; time-limited signed URLs (`300s`).
5. **Audit Trail:** Append-oriented `audit_events` table with per-organization SHA-256 hash chaining.
