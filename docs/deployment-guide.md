# Deployment Guide — KARMA AI

## Target Environments
- **Source of Truth:** GitHub (`https://github.com/nirmalya-ghosh/KARMA-AI`)
- **Frontend:** Vercel (Next.js App Router, `apps/web`)
- **Database, Auth & Storage:** Supabase PostgreSQL 17 + Supabase Auth + Private Buckets
- **Backend:** FastAPI Modular Monolith (`services/api`, Dockerized for Render or compatible Python host)

## Prerequisites
1. Configure `.env` from `.env.example` (never commit `.env`).
2. Apply SQL migrations in `supabase/migrations/` in numeric order.
3. Configure Vercel environment variables (`NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `NEXT_PUBLIC_APP_URL`).
4. Deploy backend container using `services/Dockerfile` and set `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `DATABASE_URL`, `CORS_ORIGINS`, and configured AI provider keys.
5. Verify `/api/v1/health` and `/api/v1/ready` endpoints prior to frontend traffic cutover.
