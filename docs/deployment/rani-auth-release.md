# RANI authentication release runbook

This release adds native account authentication and Google OIDC sign-in. Production must remain gated until real email delivery, Google authentication, and the public-domain configuration are verified end to end.

## Transactional email provider

Recommended first provider: Brevo SMTP. Its current free tier advertises 300 transactional emails per day, and it provides authenticated SMTP. Use these settings:

- SMTP_HOST = smtp-relay.brevo.com
- SMTP_PORT = 587
- SMTP_STARTTLS = true
- SMTP_USERNAME = Brevo SMTP login
- SMTP_PASSWORD = Brevo SMTP key (not the API key)
- SMTP_FROM = verified sender on the authenticated RANI sending domain

Authenticate a domain you own in Brevo and create a verified sender before enabling registration. Brevo's SMTP login and SMTP key are distinct from the API key. Keep all credentials in Railway's encrypted variables, never in Git or chat.

If a custom sending domain is not available yet, Gmail SMTP can be used only as a low-volume bootstrap:
- SMTP_HOST = smtp.gmail.com
- SMTP_PORT = 587
- SMTP_STARTTLS = true
- SMTP_USERNAME = the connected Gmail address
- SMTP_PASSWORD = a Google App Password, not the normal account password
- SMTP_FROM = the same Gmail address

Google App Passwords require 2-Step Verification and may be unavailable for some account types. A dedicated transactional provider and authenticated custom domain are preferred for the public launch.

## Production domain requirements

Use a domain the RANI owner controls and can manage DNS for. Attach:
- app.<your-domain> to the production web service.
- api.<your-domain> to the production API service.

Use these exact origins consistently:
- PUBLIC_BASE_URL = https://api.<your-domain>
- WEB_BASE_URL = https://app.<your-domain>
- Google authorized JavaScript origin = https://app.<your-domain>
- Google authorized redirect URI = https://api.<your-domain>/v1/auth/oidc/callback

For Brevo, authenticate a dedicated sending subdomain such as mail.<your-domain> and use a verified sender such as accounts@mail.<your-domain>. Add only the DNS records Brevo provides; do not replace existing MX/SPF records blindly. Google requires production OAuth apps to use domains the developer owns and a publicly accessible app homepage with terms and privacy-policy links on a verified domain.

## Railway API variables

Configure these on both production rani-api and rani-worker services where the application settings are loaded:

| Variable | Required value |
| --- | --- |
| ENVIRONMENT | production |
| DATABASE_URL | Production Neon PostgreSQL URL using the psycopg driver |
| API_KEY | Unique random secret, at least 32 characters |
| APP_SECRET | Unique random secret, at least 32 characters |
| CREDENTIAL_ENCRYPTION_KEY | Valid Fernet key |
| ALLOW_DEV_ACTOR_HEADER | false |
| PUBLIC_BASE_URL | https://api.<your-domain> |
| WEB_BASE_URL | https://app.<your-domain> |
| SMTP_HOST | smtp-relay.brevo.com (or the selected SMTP host) |
| SMTP_PORT | 587 |
| SMTP_USERNAME | Provider SMTP username |
| SMTP_PASSWORD | Provider SMTP key or Gmail App Password |
| SMTP_FROM | Verified sender address |
| SMTP_STARTTLS | true |
| OIDC_ISSUER | https://accounts.google.com |
| OIDC_CLIENT_ID | Google OAuth web client ID |
| OIDC_CLIENT_SECRET | Google OAuth web client secret |
| OIDC_REDIRECT_URI | https://api.<your-domain>/v1/auth/oidc/callback |

Never commit these values to Git. Enter credentials in Railway's encrypted variable settings.

## Production web variables

For the Railway web service:
- RANI_API_BASE_URL = https://api.<your-domain>.
- RANI_API_KEY = exactly the same secret as the API service's API_KEY; keep it server-side and never prefix it with NEXT_PUBLIC_.
- NEXT_PUBLIC_RANI_OIDC_ENABLED = true only after the API's Google OIDC settings are complete.

The web service root directory is web. The production container is built from web/Dockerfile.

## Google OAuth console

Create a production OAuth 2.0 Web application client in a production Google Cloud project. Configure:
- Authorized JavaScript origin: https://app.<your-domain>
- Authorized redirect URI: https://api.<your-domain>/v1/auth/oidc/callback

Set the resulting issuer, client ID, client secret and redirect URI in Railway. Complete the app branding, homepage, terms and privacy policy on the verified domain before opening sign-in to public users. Do not enable the Google button until these settings are live.

## Release sequence

1. Verify API tests, PostgreSQL migration tests, web security/preflight tests, Next.js build and web Docker image build.
2. Deploy the API and web services to the isolated Railway staging project.
3. Configure a real SMTP sender on staging and verify actual inbox delivery for registration and password reset; verify token expiry and one-time use.
4. Configure a separate Google OAuth test client and verify sign-in on staging.
5. Create a Neon production restore point before applying migrations.
6. Configure production domains, SMTP and Google OAuth credentials; verify production configuration before deployment.
7. Merge the reviewed PR and deploy API, worker and web services.
8. Verify migration head, service health, secure cookies, native auth, Google sign-in, email delivery and provider integrations.

## Current known external gates

- A domain owned by the RANI owner, with DNS access, is required for production branding, OAuth domain policy and authenticated branded email.
- SMTP provider account, authenticated sending domain, SMTP credentials and verified sender are not yet configured.
- Google production OAuth web client credentials and verified-domain branding are not yet configured.
- Vercel's GitHub namespace is not connected. Railway is the selected web hosting path; Vercel is optional.

The production database and production services must remain unchanged until the staging and provider gates pass.
