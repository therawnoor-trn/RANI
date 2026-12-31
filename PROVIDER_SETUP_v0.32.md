# RANI provider setup — v0.32

This guide covers the provider connection flows that are implemented in the current build. Keep all secrets in the server-side environment or enter them only into RANI's authenticated same-origin connection form. Never put provider secrets in `NEXT_PUBLIC_*` variables, source control, screenshots, or chat messages.

## Before connecting anything

1. Deploy the API and web app behind HTTPS. Telegram and WhatsApp webhooks require a publicly reachable HTTPS API URL.
2. Set `PUBLIC_BASE_URL` to the public API origin and `WEB_BASE_URL` to the public web origin.
3. Set a unique `API_KEY`, `APP_SECRET`, and a valid Fernet `CREDENTIAL_ENCRYPTION_KEY`. Disable `ALLOW_DEV_ACTOR_HEADER` in production and configure trusted OIDC sign-in before inviting users.
4. Apply database migrations and verify `/health` on the API and `/api/health` on the web app.
5. Sign in and select a workspace. Connection records and credentials are scoped to that workspace.

## Gmail

1. Create a Google Cloud project and configure the OAuth consent screen for the intended test/production audience.
2. Enable the Gmail API.
3. Create an OAuth client of type **Web application**.
4. Add this exact authorized redirect URI: `https://YOUR_API_HOST/v1/connections/gmail/callback`.
5. Set `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and `GOOGLE_REDIRECT_URI` to the client values and exact callback URI, then restart the API.
6. In RANI → Connections, choose **Connect with Google** and complete Google's consent flow.
7. After redirect, the account should appear in Connected accounts. Use **Sync now** to perform the bounded initial backfill and subsequent incremental Gmail History sync.

Requested scopes are Gmail read-only, compose, and send. Google may require OAuth verification or test-user allowlisting depending on the consent-screen configuration. A successful connection does not mean Google has approved the app for unrestricted public use.

## Telegram

1. Create a bot with Telegram's official BotFather and copy its token.
2. Ensure `PUBLIC_BASE_URL` is the publicly reachable HTTPS origin for the API.
3. In RANI → Connections, paste the token into the Telegram card and submit. RANI validates the token with Telegram, stores it encrypted, and registers the webhook.
4. The bot must be able to receive updates through that webhook. Test by messaging the bot and checking the unified inbox.

The bot token is secret. If exposed, revoke it with BotFather and reconnect using the replacement token.

## WhatsApp Business Cloud API

1. Create/configure a Meta developer app and WhatsApp Business account; complete the required business verification and phone-number setup.
2. Obtain the WhatsApp **Phone Number ID** and an access token with the required WhatsApp Business messaging permissions.
3. Set `PUBLIC_BASE_URL` to the public HTTPS API origin, `WEBHOOK_VERIFY_TOKEN` to a long random verification string, and `WHATSAPP_APP_SECRET` to the Meta app secret used for webhook signature validation.
4. Configure the Meta webhook callback to `https://YOUR_API_HOST/v1/connections/webhooks/whatsapp`, subscribe to the required WhatsApp message fields, and use the same verify token.
5. In RANI → Connections, submit the Phone Number ID and access token. RANI validates the number/token and stores the token encrypted.

Meta's business verification, token lifecycle, messaging-window and template rules apply. Use a production-grade long-lived/system-user token for deployment rather than a short-lived developer token.

## Facebook Pages and Instagram professional messaging

This build implements the Facebook Login / Messenger Platform path for Facebook Pages and Instagram professional accounts linked to those Pages. It does **not** implement the separate Instagram Login API path (`graph.instagram.com`). Personal Instagram accounts are not supported.

1. Create a Meta developer app and add the Facebook Login and Messenger Platform products. Configure the app's business portfolio and required app settings.
2. Set `META_APP_ID`, `META_APP_SECRET`, `META_OAUTH_REDIRECT_URI` (exactly `https://YOUR_API_HOST/v1/connections/meta/callback`), `META_GRAPH_VERSION`, and a strong `WEBHOOK_VERIFY_TOKEN`. Set `PUBLIC_BASE_URL` to the public HTTPS API origin.
3. In the Meta app's Facebook Login settings, register the exact redirect URI. In RANI → Connections, choose **Connect Facebook Pages** or **Connect Instagram** and authorize the Pages you manage. Either action discovers eligible Pages and any linked Instagram professional account returned by Meta.
4. The authorization requests `pages_show_list`, `pages_read_engagement`, `pages_manage_metadata`, `pages_messaging`, `instagram_basic`, and `instagram_manage_messages`. Meta may require Advanced Access, business verification, App Review and approved use cases before accounts outside app roles can be connected.
5. Configure the Meta Webhooks product to call `https://YOUR_API_HOST/v1/connections/webhooks/meta`, using the same `WEBHOOK_VERIFY_TOKEN`. Subscribe the Page object to the `messages` field and configure the Instagram messaging fields required by the selected Meta product/use case. Ensure the app is subscribed to the relevant Page(s).
6. Meta webhook POST requests are validated against `META_APP_SECRET` using `X-Hub-Signature-256`. Valid inbound message events are deduplicated and normalized into RANI's unified conversation model.

The implemented Instagram route is specifically Messenger API for Instagram with a professional account linked to a Facebook Page. If you need Instagram Login without a linked Facebook Page, that is a separate OAuth/token/webhook integration and is not represented as supported here. Outbound Page/Instagram messaging adapters, media, message templates, and delivery reconciliation remain future work.

## Disconnect and data handling

The Connections page lists provider, account label, identifier and status only; it never returns stored credential ciphertext. Disconnect removes the stored credential from RANI and marks the account disconnected. It does not revoke the provider token at Google, Telegram or Meta; revoke it in the provider console as well when you need to invalidate it completely.

Outbound sending remains a separate, permissioned workflow. A connected account alone does not authorize RANI to send messages autonomously. Approval and explicit-confirmation safeguards remain in force.

## Current verification boundary

The connection UI and same-origin server proxies are implemented in v0.31. Actual provider authorization requires the operator's provider credentials, a configured HTTPS deployment and any required provider-side review. The current development container cannot verify those external account flows or a production Next.js build because package-registry DNS is unavailable.

## Meta Graph API version

The WhatsApp Cloud API adapter uses the configurable `META_GRAPH_VERSION` setting. The default in this build is `v27.0`, matching Meta's currently documented latest Graph API version as of this release. Pin and review this version deliberately during future upgrades rather than relying on an unversioned endpoint. See Meta's [Graph API overview](https://developers.facebook.com/docs/graph-api) and [platform versioning guide](https://developers.facebook.com/docs/graph-api/guides/versioning).


## Facebook Messenger and linked Instagram replies (v0.33 backend capability)

RANI supports approval-gated text replies for Facebook Pages and linked Instagram professional accounts using the Messenger Platform Send API. The Page access token is used with `POST /{PAGE-ID}/messages`; the recipient must be the Page-scoped/Instagram-scoped participant ID learned from an inbound conversation. The API only sends a `RESPONSE` message when the latest inbound message is within the standard 24-hour window.

To request a send, create a durable approval through `POST /v1/approvals` with the connected account ID, action `facebook_messenger_send` or `instagram_messaging_send`, and payload containing exactly `conversation_id` and `text`. An owner/admin must approve it and then execute it through the existing approval endpoints. RANI verifies that the conversation belongs to the same workspace and connected account, records the outbound message in the unified timeline, and does not blindly retry uncertain provider outcomes.

The standard messaging window and message type rules are defined by Meta. This release does not implement proactive marketing messages, message tags, sponsored messages, the standalone Instagram Login messaging API, or unreviewed autonomous sends.
