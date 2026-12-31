# RANI implementation status — v0.37

## Focus: approved Gmail attachments

### Implemented
- Gmail reply approvals now accept an optional `attachments` array while preserving the existing required reply fields and conversation binding.
- Each attachment must provide a filename, declared MIME type and base64 data.
- Attachment count is capped at five and combined decoded size at 5 MiB.
- Filenames are reduced to a basename and checked for invalid/control characters and excessive length.
- Supported types are PDF, PNG, JPEG, UTF-8 plain text and UTF-8 CSV. PDF/PNG/JPEG signatures are checked against the declared type; text payloads must decode as UTF-8.
- Canonicalized attachment data is included in the immutable approval payload and payload hash.
- Gmail provider adapter builds MIME multipart messages with the validated attachments; the Gmail `threadId`, `In-Reply-To` and `References` reply semantics remain intact.
- Added tests for multipart MIME construction, accepted attachment approval, and declared-type/signature mismatch rejection.

### Verification
- `python -m pytest -q apps/api/tests apps/web/tests`: **90 passed**.
- `python -m compileall -q apps/api/app`: passed.
- ZIP integrity verified after packaging.

### Limitations
- Attachment submission is available through the approval API contract; a polished browser file-picker/composer is not yet implemented.
- No live Gmail delivery test is claimed. Gmail credentials, provider authorization and real-world delivery remain unverified.
- Next.js production build and browser E2E remain unverified because frontend dependencies are not installed in this environment.
- The 5 MiB application limit is intentionally conservative; provider-side limits may differ.
