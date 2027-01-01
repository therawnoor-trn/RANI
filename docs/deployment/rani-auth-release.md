# RANI authentication release runbook

This release adds native account authentication and an optional Google OIDC provider. Do not enable production traffic until the staging checks and provider configuration below are complete.

## Railway API variables

Configure these on the production `rani-api` service:

| Variable | Required value |
| --- | --- |
| `ENVIRONMENT` | `production` |
| `DATABASE_URL` | Production Neon PostgreSQL URL using the psycopg driver |
| `API_KEY` | Unique random secret, at least 32 characters |
| `APP_SECRET` | Unique random secret, at least 32 characters |
| `CREDENTIAL_ENCRYPTION_KEY` | Valid Fernet key |
| `ALLOW_DEV_ACTOR_HEADER` | `false` |
| `PUBLIC_BASE_URL` | `https://rani-api-production.up.railway.app` |
| `WEB_BASE_URL` | Exact public production web origin |
| `SMTP_HOST` | SMTP provider host |
| `SMTP_PORT` | Usually `587` |
| `SMTP_USERNAME` | Provider SMTP username |
| `SMTP_PASSWORD` | Provider SMTP credential or app password |
| `SMTP_FROM` | Verified sender address |
| `SMTP_STARTTLS` | `true` for port 587 |
| `OIDC_ISSUER` | `https://accounts.google.com` |
| `OIDC_CLIENT_ID` | Google OAuth web client ID |
| `OIDC_CLIENT_SECRET` | Google OAuth web client secret |
| `OIDC_REDIRECT_URI` | `https://rani-api-production.up.railway.app/v1/auth/oidc/callback` |

Never commit these values to Git. Enter credentials in Railway's encrypted variable settings.

For Gmail SMTP, use `smtp.gmail.com:587`, STARTTLS, the Gmail address as username, and a Google App Password (not the normal account password). A transactional email provider is preferable for sustained production delivery.

## Production web variables

For the web deployment (Railway or Vercel):

- `RANI_API_BASE_URL`: the production API base URL.
- `RANI_API_KEY`: exactly the same secret as the API service's `API_KEY`; keep it server-side and never prefix it with `NEXT_PUBLIC_`.
- `NEXT_PUBLIC_RANI_OIDC_ENABLED=true`: only after the API's Google OIDC settings are complete.

The web service root directory is `web`. The production container is built from `web/Dockerfile`.

## Google OAuth console

Create an OAuth 2.0 **Web application** client. Add this exact authorized redirect URI:

`https://rani-api-production.up.railway.app/v1/auth/oidc/callback`

Set the resulting issuer, client ID, client secret and redirect URI in the API variables above. Do not enable the Google button until these settings are live.

## Release sequence

1. Verify API tests, PostgreSQL migration tests, web security/preflight tests, Next.js build and web Docker image build.
2. Deploy the API and web services to the isolated Railway staging project.
3. Verify `/health`, `/ready`, web `/api/health`, same-origin API proxying, account registration, verification, login, logout and password recovery with a real SMTP sink/provider.
4. Create a Neon production restore point before applying migrations.
5. Configure production SMTP and Google OAuth credentials, then verify production configuration before deployment.
6. Merge the reviewed PR and deploy API, worker and web services.
7. Verify migration head, service health, secure cookies, sign-in flows and provider integrations.

## Current known external gates

- Production SMTP credentials and verified sender are not yet configured.
- Google OAuth web client credentials are not yet configured.
- Vercel's GitHub namespace is not connected. The staging frontend is being validated on Railway; Vercel is optional if the production web service is also hosted on Railway.

The production database and production services must remain unchanged until the staging and provider gates pass.
