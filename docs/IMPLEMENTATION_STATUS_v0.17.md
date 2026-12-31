# RANI v0.17 — Queen identity and persona settings

## Product/UI changes
- Established RANI's female AI identity in the workspace brand and presence labels.
- Updated the overview welcome language to address RANI as "Your Queen" and changed the intelligence panel to "RANI is at your side."
- Added a dedicated **Your Queen** workspace section.
- Added persona controls for personality, communication style, proactive presence, visual presentation and accent colour.
- Added a live persona preview and a reset-to-default action.
- Persisted persona preferences in browser local storage under `rani.persona.v1`.
- Added a colourful violet/pink gradient visual identity with blue and emerald accent alternatives, while retaining the familiar messaging-first navigation and conversation layout.
- Added responsive styles for the persona editor and preview.
- Updated document title and description to RANI's product identity.

## Persona and safety boundaries
- This is the first client-side persona settings foundation, not an adaptive AI personality model.
- Settings are local to the current browser/device; cross-device sync requires authenticated user profiles and a backend preference endpoint.
- The persona controls affect presentation and communication preferences only. They do not grant additional tool permissions or bypass action approvals.
- Future preference adaptation should be based on explicit feedback and user-approved settings, with a visible reset option. It must not use manipulative emotional attachment or pressure.

## Verification
- Backend regression suite: **39 passed**.
- Python compile check (`compileall`): passed.
- Frontend production build: **not verified**. `npm install --no-audit --no-fund` timed out in this environment; Next.js and React dependencies were unavailable.
- Global TypeScript syntax/type invocation was attempted but could not complete because the Next.js and React type packages were not installed. Existing `replaceAll` usage also requires the project's ES2021 target, as already used by the app source.
- No backend API or provider behavior was changed. No live provider messages were sent.
