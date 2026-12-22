# Deployment

Shetu runs on three managed services, all on free plans. Set each up once; after that, pushes to `main` redeploy the web app automatically, and the API redeploys from the Render dashboard (or automatically, if Render is connected to the GitHub repository).

| Component | Service | Live address |
|---|---|---|
| Database | Neon (PostgreSQL) | private connection string |
| API | Render (Docker) | https://shetu-api.onrender.com |
| Web | Vercel (Next.js) | https://shetu-congress.vercel.app |

Keys and connection strings go only into each service's settings. Never commit them and never paste them into chats or issues.

## 1. Database: Neon

1. Sign in at [neon.tech](https://neon.tech) with GitHub and create a project named `shetu` in **AWS Asia Pacific 1 (Singapore)**. Only the Postgres database service is needed.
2. Open **Connect**. Keep branch `production`, database `neondb`, role `neondb_owner` and connection pooling on.
3. Choose **Show password** and copy the full connection string (`postgresql://…?sslmode=require&channel_binding=require`). This becomes `SHETU_DATABASE_URL`.

The schema is created by Alembic when the API starts; nothing needs to be run in Neon.

## 2. API: Render

1. At [render.com](https://render.com) choose **New → Web Service** and select `team-anomaly-ai/shetu-congress` (or paste the public repository URL).
2. Settings:

   | Field | Value |
   |---|---|
   | Name | `shetu-api` |
   | Language | Docker |
   | Branch | `main` |
   | Region | Singapore |
   | Root Directory | `apps/api` |
   | Dockerfile Path | `./Dockerfile` |
   | Instance type | Free |
   | Health Check Path (Advanced) | `/livez` (not `/healthz`, which queries the database) |

3. Environment variables (do not paste a local `.env`, which sets `SHETU_ENVIRONMENT=local`; the Docker image already sets production):

   ```
   SHETU_DATABASE_URL=<Neon connection string>
   SHETU_CORS_ORIGINS=["https://shetu-congress.vercel.app","https://shetu-delta.vercel.app","http://localhost:3000"]
   SHETU_AI_PROVIDER=groq
   SHETU_AI_FALLBACK=gemini,anthropic
   SHETU_GROQ_API_KEY=<Groq key>
   SHETU_GROQ_MODEL=qwen/qwen3.8-27b
   SHETU_GEMINI_API_KEY=<Gemini key>
   SHETU_GEMINI_MODEL=gemini-3.5-flash
   SHETU_ANTHROPIC_API_KEY=<Anthropic key>
   ```

4. Deploy. A healthy first start logs `Running upgrade -> …, initial schema`, `seed.inserted` and `startup environment=production provider=groq`.
5. Check https://shetu-api.onrender.com (status page) and `/healthz`.

Uptime monitors must also call `/livez`. `/healthz` queries Neon, and frequent calls keep it awake until its monthly free compute hours run out, which took the demo down on 22 December 2026.

The free instance sleeps after about 15 minutes without traffic and takes up to a minute to wake. Open the status page a few minutes before testing, presenting or recording.

## 3. Web: Vercel

First-time setup with the Vercel CLI, run from the web app folder:

```powershell
cd apps/web
npx vercel login
npx vercel link            # Create a new project → name "shetu" → connect the Git repository → code directory ./ → do not customize settings
npx vercel env add NEXT_PUBLIC_API_URL production   # value: https://shetu-api.onrender.com
```

Then in the Vercel dashboard set **Settings → Build and Deployment → Root Directory** to `apps/web`. From then on every push to `main` deploys automatically; no manual deploys are needed. (With the root directory set, a manual `npx vercel --prod` must be run from the repository root, not from `apps/web`.)

The public address `shetu-congress.vercel.app` is a project domain (`npx vercel domains add shetu-congress.vercel.app shetu`); the original `shetu-delta.vercel.app` still works.

## 4. Connect the two

The API only accepts browser requests from origins listed in `SHETU_CORS_ORIGINS`. Whenever the web address changes, update that variable in Render and redeploy.

## Choosing the model

Models are configuration, not code. If a provider retires a model, list what your key can use and update the `*_MODEL` variable:

```bash
cd apps/api
uv run python -c "from shetu_api.config import Settings; from google import genai; s=Settings(); print([m.name for m in genai.Client(api_key=s.gemini_api_key).models.list()])"
```

`SHETU_AI_FALLBACK` lets the API try the next provider if the main one is overloaded, out of its daily limit or down. Free tiers have daily limits (Groq counts tokens per day), so do not run evaluations on the same keys just before a demo.

## Resetting the demo data

Sign in as HR (Farzana Haque), open **Leaves** and press **Reset demo data**.

If the app cannot be used:

1. In the Neon **SQL Editor**:

   ```sql
   TRUNCATE people, leaves, duties, assignments, availability, transcript_turns,
            change_requests, return_items, audit_events CASCADE;
   ```

2. In Render: **Manual Deploy → Restart service**. The API finds an empty database and reseeds it.

Do this right before recording a demo so every walkthrough starts clean.

## Roll back a release

1. `git revert` the release on `main`, but keep any new file in `apps/api/migrations/versions/`, then push. Render and Vercel deploy the older code on the newer schema, so migrations have to stay readable for the version before them (new required columns need a database default).
   A release that was merged as a merge commit is reverted with `git revert -m 1 <merge commit>`. That also removes the release's new migration file, so put it back before you push: `git checkout <merge commit> -- apps/api/migrations/versions/<file>`, then commit. For pull request 28 the merge commit is `878e617` and the file is `f1a7c3d9e5b8_return_proposals.py`.
2. Do not use the "Rollback" button in Render after a release with a migration: the older image does not contain the migration that the database is on, so `alembic upgrade head` stops and the API does not start.
3. Only if the schema itself is the problem: `uv run alembic downgrade -1` from `apps/api` of the newer version, with `SHETU_DATABASE_URL` set to the live database, then step 1 without the migration file.

## If the migration `f1a7c3d9e5b8` stops

It allows one return decision per duty. Equal copies are merged. If it finds two different decisions for one duty, it names the leave and the duty, changes nothing and stops, so the new version does not start and Render keeps the old one running. To continue:

1. List them: `select leave_id, duty_id, count(*) from return_items group by leave_id, duty_id having count(*) > 1;`
2. Ask the employee which decision stands. The audit log of that leave shows who answered what and when.
3. Delete the other row by its `id`, then deploy again.
