# RANI v0.16 — Messaging-first interface refresh

## UI changes
- RANI now opens directly into Messages rather than the overview dashboard.
- Renamed the inbox heading to Messages and simplified the supporting copy.
- Reworked the visual system into a light, WhatsApp-inspired workspace: clean white panels, soft neutral backgrounds, green accents and clearer contrast.
- Chat list now has a familiar search-first layout and clearer selected-conversation state.
- Conversation area uses a soft chat wallpaper, white incoming bubbles and green outgoing bubbles.
- Draft composer is styled like a familiar messaging input and continues to be explicitly local-only; it does not send messages.
- Updated workspace navigation, overview cards, connections, approvals and activity to use the same visual language.
- Responsive mobile layout keeps the conversation list and chat readable on smaller screens.

## Verification
- Backend regression suite: 39 passed.
- Frontend production build: not run. `npm install --no-audit --no-fund` timed out, and dependencies were unavailable in this environment.
- No API, provider, approval, or sending behavior was changed in this UI-only milestone.
- No live provider messages were sent.
