# RANI authentication release runbook

This release adds native email/password account authentication. Signup does not verify the submitted email and leaves email_verified_at unset. The OIDC callback refuses to auto-link an unverified native password account; future Google linking must use an authenticated, explicit account-link flow. Google OIDC remains disabled until RANI has a verified domain and a configured Google OAuth client.

## Transactional email provider

Recommended first provider: Brevo SMTP. Use these settings:

- SMTP_HOST = smtp-relay.brevo.com
- SMTP_PORT = 587
- SMTP_STARTTLS = true
- SMTP_USERNAME = Brevo SMTP login
- SMTP_PASSWORD = Brevo SMTP key (not the API key)
- SMTP_FROM = verified sender on an authenticated sending domain

Authenticate a domain you own in Brevo and create a verified sender before enabling password-recovery email. Native account creation does not send verification email. Brevo's SMTP login and SMTP key are distinct from the API key. Keep all credentials in Railway's encrypted variables, never in Git or chat.

If a custom sending domain is not available yet, a mailbox provider's authenticated SMTP can be considered for a low-volume private test only. Public account email should use an authenticated sending domain to meet mailbox-provider requirements and improve deliverability.

## Current shared-domain hosting

RANI is currently using shared hosting URLs, with no custom domain purchase:

- Public Wix site: https://headless-tctzzhvmhsd-therawnoor-140a.wix-site-host.com/
- Production web: https://rani-web-production.up.railway.app
- Production API: https://rani-api-production.up.railway.app

The production app and API URLs are HTTPS and can be used for private email/password testing. A custom domain is not required for this first private test release.

For a later public launch, attach domains you own:
- app.<your-domain> to the production web service.
- api.<your-domain> to the production API service.
- mail.<your-domain> as the authenticated Brevo sending domain.

Google production OAuth branding requires a verified domain, public homepage, and privacy-policy links on a domain the app owner controls. Therefore Google sign-in stays off while RANI uses only shared hosting URLs.

## Railway API variables

Configure these on production rani-api:

| Variable | Required value |
| --- | --- |
| ENVIRONMENT | production |
| DATABASE_URL | Runtime Neon PostgreSQL URL using the restricted application role and psycopg driver |
| MIGRATION_DATABASE_URL | Neon PostgreSQL URL using the database owner role; used only for Alembic migrations and unset before the API process starts |
| API_KEY | Existing unique secret, at least 32 characters |
| APP_SECRET | Existing unique secret, at least 32 characters |
| CREDENTIAL_ENCRYPTION_KEY | Existing valid Fernet key |
| ALLOW_DEV_ACTOR_HEADER | false |
| PUBLIC_BASE_URL | https://rani-api-production.up.railway.app |
| WEB_BASE_URL | https://rani-web-production.up.railway.app |
| SMTP_HOST | smtp-relay.brevo.com |
| SMTP_PORT | 587 |
| SMTP_USERNAME | Brevo SMTP login |
| SMTP_PASSWORD | Brevo SMTP key |
| SMTP_FROM | Verified sender address |
| SMTP_STARTTLS | true |
| OIDC_ISSUER | Leave empty until Google sign-in is enabled |
| OIDC_CLIENT_ID | Leave empty until Google sign-in is enabled |
| OIDC_CLIENT_SECRET | Leave empty until Google sign-in is enabled |
| OIDC_REDIRECT_URI | Leave empty until Google sign-in is enabled |

Keep DATABASE_URL on the restricted application role. MIGRATION_DATABASE_URL is a separate owner-level credential used only during startup migrations; the container unsets it before launching the API process. Never commit either value to Git. Enter credentials in Railway's encrypted variable settings.

## Production web variables

For the Railway web service:
- RANI_API_BASE_URL = https://rani-api-production.up.railway.app.
- RANI_API_KEY = exactly the same secret as the API service's API_KEY; keep it server-side and never prefix it with NEXT_PUBLIC_.
- NEXT_PUBLIC_RANI_OIDC_ENABLED = false until Google OIDC has been configured and verified.

The web service root directory is web. The production container is built from web/Dockerfile.

## Release sequence

1. Verify API tests, PostgreSQL migration tests, web security/preflight tests, Next.js build and web Docker image build.
2. Deploy the API and web services to the isolated Railway staging project.
3. Configure a real SMTP sender on staging and verify actual inbox delivery for password reset; verify token expiry and one-time use. Registration intentionally sends no email and directs the user to sign in.
4. Create a Neon production restore point before applying migrations.
5. Configure production shared URLs, SMTP credentials and sender; verify production configuration before deployment.
6. Merge the reviewed PR and deploy the API and web services. There is no separately deployed worker service in the current Railway topology.
7. Verify migration head, service health, secure cookies, registration (without verification email), login, password reset and session revocation.

## Optional Google sign-in

Google OIDC can be enabled later by creating a Google OAuth Web application client and configuring:
- Authorized JavaScript origin: the final RANI app origin.
- Authorized redirect URI: https://<final-api-host>/v1/auth/oidc/callback.
- OIDC_ISSUER = https://accounts.google.com
- OIDC_CLIENT_ID and OIDC_CLIENT_SECRET = values from Google Cloud.
- OIDC_REDIRECT_URI = the exact authorized redirect URI.
- NEXT_PUBLIC_RANI_OIDC_ENABLED = true only after the API credentials and domain verification are complete.

Do not enable the Google button until these settings are live and tested.

## Production database role gate\n\nThe production Neon branch currently has no dedicated RANI runtime role. Before promotion, create a restricted role for the API with only the required application-table DML and sequence privileges, then set DATABASE_URL to that role. Keep MIGRATION_DATABASE_URL on the owner role for startup migrations only. Do not run the API with the database owner credential. The staging branch already uses a restricted rani_staging role and has been verified against migration 0018.\n\n## Login abuse protection

The API uses database-backed, HMAC-keyed five-minute throttles shared across replicas: login allows 60 attempts per source IP and 10 per email/source-IP pair; registration allows 30 per IP and 5 per pair; password-reset requests allow 30 per IP and 3 per pair. Failed logins are throttled without permanently locking the account, reducing targeted account-denial risk. Only keyed hashes are stored, not raw email addresses or IPs. On public Railway ingress, the edge overwrites X-Real-IP with the visitor IP. The web auth proxy forwards that value as X-RANI-Client-IP over its API-key-authenticated server-to-server call; the API validates the address and never trusts arbitrary X-Forwarded-For values. Private-network callers must be treated as trusted services within the same Railway environment. Database migrations run with a separate owner-role URL; the API runtime keeps its restricted database role.

## Current external gates

- Brevo SMTP key and verified sender are required for password recovery only. Account creation does not require email verification.
- A domain you control is recommended and required for authenticated branded email and public Google OAuth branding.
- Google sign-in is intentionally deferred; native email/password authentication is the first release.
- The production database and services must remain unchanged until staging and provider gates pass.
