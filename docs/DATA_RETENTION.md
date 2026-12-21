# Data Retention & Privacy Schedule (DPDP Act, India)

Every table holding personal data has an explicit retention window and deletion behavior.
Automated cleanup runs daily via `api/scripts/purge_retention.py`.

| Table | Personal Data Columns | Retention Window | On Account Deletion | Daily Purge Job |
| --- | --- | --- | --- | --- |
| `customers` | `email`, `full_name`, `phone`, `password_hash` | Active account + anonymized tombstone | Anonymized (`deleted-<public_id>@removed.invalid`, name `"Deleted Customer"`, phone/password nulled) | None |
| `addresses` | `recipient_name`, `phone`, `line1`, `line2`, `pin_code` | Active account | Deleted permanently | None |
| `orders` | `customer_name`, `customer_phone`, `customer_email`, `shipping_address_json`, `notes`, `gstin` | **8 years** (GST accounting law) | PII anonymized (`customer_name`, `phone`, `email`, street line, `notes`); financial row kept with `legal_retention = 1`, `anonymized_at` stamped | Never deleted (tax law) |
| `shortlists` / `shortlist_items` | `name` | Active account | Deleted permanently | None |
| `back_in_stock_requests` | `email` | Until restock notified or account deleted | Deleted permanently | None |
| `newsletter_subscribers` | `email` | Until unsubscribed | Email replaced with anonymized placeholder, `status = 'unsubscribed'` | None |
| `newsletter_consent_log` | `email`, `ip_hash` (SHA-256 HMAC, no raw IP) | Proof of consent (append-only) | Kept without raw IP | None |
| `login_codes` | `email`, `ip_address` | **30 days** | Expired/used | Deleted after 30 days |
| `customer_sessions` | `ip_address`, `user_agent` | **90 days** after expiry/revocation | Revoked immediately | Deleted 90 days post-expiry |
| `admin_sessions` | `ip_address`, `user_agent` | **90 days** after expiry/revocation | N/A | Deleted 90 days post-expiry |
| `customer_security_events` | `ip_address`, `user_agent` | **90 days** for IP/UA | Event kept | `ip_address` and `user_agent` nulled after 90 days |
| `audit_log` | `ip_address`, `user_agent` | **90 days** for IP/UA | Audit record kept | `ip_address` and `user_agent` nulled after 90 days |
| `carts` / `cart_items` | Session token | **60 days** (abandoned) | N/A | Deleted after 60 days idle |
| `contact_messages` | `name`, `phone`, `email`, `message` | **365 days** | N/A | PII anonymized after 365 days |
| `custom_enquiries` / `studio_set_enquiries` | `name`, `phone`, `studio_name`, `notes` | **365 days** | N/A | Reviewed annually |
| `reviews` | `reviewer_name` | Published lifecycle | Exported in data export | Moderated in admin |

## Cron / Systemd Timer Command
```bash
# Dry run check
api/.venv/bin/python api/scripts/purge_retention.py --dry-run

# Daily 03:30 UTC
30 3 * * * cd /srv/backdrop-imperia/api && .venv/bin/python scripts/purge_retention.py >> /var/log/backdrop-purge.log 2>&1
```

## Data Export
`POST /api/v1/account/export-data` returns a full JSON snapshot covering: `profile`, `addresses`, `orders`, `shortlists`, `back_in_stock_requests`, `newsletter_subscriptions`, `reviews`, and `security_events`.
