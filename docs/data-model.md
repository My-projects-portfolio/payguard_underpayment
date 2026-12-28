# PayGuard data model (Layer 1)

Seven tables, defined in `src/payguard/db/models.py` and created by the Alembic scripts in `migrations/versions/`.

```mermaid
erDiagram
    users ||--o| profiles : has
    users ||--o{ requests : makes
    requests ||--o{ documents : contains
    users ||--o{ conversations : starts
    requests |o--o{ conversations : "may be about"
    conversations ||--o{ messages : contains
    audit_log
```

| Table | One row is | Main columns |
|---|---|---|
| `users` | A person who can sign in | `email` (unique), `password_hash`, `role`, `is_active` |
| `profiles` | Extra details about one user | `display_name`, `default_award_code`, `consent_given_at` |
| `requests` | One pay check or question | `user_id`, `type`, `status`, `award_code`, `completed_at` |
| `documents` | One uploaded file's record | `request_id`, `kind`, `filename`, `sha256`, `storage_path`, `size_bytes` |
| `conversations` | One chat | `user_id`, `request_id` (optional), `title` |
| `messages` | One line in a chat | `conversation_id`, `role`, `content`, `citations` |
| `audit_log` | One recorded action | `actor`, `action`, `entity_type`, `entity_id`, `details` |

Every table has `created_at` in UTC. Every table except `profiles` has a random UUID `id`; `profiles` uses `user_id` as its key, so each user has at most one.

## Rules the database enforces
- Two users can't have the same email.
- `role`, `type`, `status` and `kind` accept only the values in `domain/enums.py`.
- Deleting a user deletes their profile, requests, documents, conversations and messages.
- Deleting a request keeps its conversations and clears their link to it.
- `audit_log` has no foreign keys, so its rows stay when a user is deleted. Never put private data in `details`.

## Where files are stored
The database holds a file's record, not the file. `storage_path` says where the file is, and `sha256` is a fingerprint that shows whether it has changed.
