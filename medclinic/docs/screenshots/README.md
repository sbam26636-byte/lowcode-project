# MedClinic CA2 — Notification screenshots

Test date: 7 December 2026.

1. [Make scenario](01-make-webhook-gmail.webp) — The Webhook and Gmail modules ran successfully after a manual `curl` request with the event `result_available`. The webhook returned HTTP 200.
2. [Gmail notification](02-gmail-notification.webp) — The generic demo email arrived in the test inbox. The sender's email address is redacted in this copy.

3. [MedClinic Laboratory](03-medclinic-available.webp) — Two fictional exams are listed as Available. This screenshot records their status in MedClinic.
The Make and Gmail screenshots document the manual webhook test. The notification triggered by the MedClinic **Mark as available** button still needs end-to-end verification.
