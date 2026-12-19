# Task 2: Design for "Employee becomes Inactive"

**Requirement:** when an employee becomes Inactive, the system must (1) send an email, (2) create an audit log,
(3) notify another system, and (4) retry if the API call fails.

## 1. Idea in one paragraph
Do the **important local work straight away** (change the status and write the audit log in one database transaction).
Do the **slow, can-fail work in the background** (the email and the call to the other system) as separate tasks with retries.
That way the person who clicks "deactivate" never fails because an email server or someone else's API is down.

## 2. Flow
```
PATCH status=INACTIVE
   │
   ├─ one database transaction ──────────────────────────────
   │    1. save status = INACTIVE
   │    2. save audit log "EMPLOYEE_DEACTIVATED"
   └─ transaction committed
        ├─► Task A: send email (employee + HR)      → audit log EMAIL_SENT or EMAIL_FAILED
        └─► Task B: POST to the other system        → audit log WEBHOOK_SENT or WEBHOOK_FAILED
             (if a task fails: wait, retry, up to 5 more times)
```
How it is built: `employees/signals.py` notices the ACTIVE → INACTIVE change (a `pre_save` signal remembers the old
status, a `post_save` signal compares it with the new one). `employees/tasks.py` holds the two Celery tasks.

## 3. Main decisions

| Decision | Reason |
|---|---|
| Audit log saved in the **same transaction** as the status change | Both are saved or neither is, so the log always matches the data. |
| Tasks queued **after the commit** | Nobody is emailed about a change that was rolled back. |
| **Two separate tasks** | If the email fails, the other-system call still runs, and the other way round. |
| **Retry with growing waits** (5, 10, 20, 40, 80 seconds, max 5 retries) | Gives a struggling system time to recover. |
| **Retry only temporary errors** (timeout, no connection, 5xx, 408, 429) | A 400 or 404 would fail every time, so it is logged as failed at once. |
| **`event_id`** sent in the data and as the `Idempotency-Key` header | If the same event arrives twice, the other system can ignore the copy. |
| Task gets a **copy of the data** (id, name, email, department) | It still works if the employee is edited or deleted before it runs. |
| **Final failure is saved** in the audit log | Nothing fails silently. |
| Only the **ACTIVE → INACTIVE change** triggers it | Saving INACTIVE again sends nothing. |
| **Signals** start the flow | A save from the API, the admin or the shell all trigger it, so the rule cannot be skipped. A plain function call is a valid alternative that is easier to see. |

## 4. What if something breaks?

| Problem | What happens |
|---|---|
| Email server down | Email task retries. The API response and the other-system call are not affected. After 5 retries `EMAIL_FAILED` is saved. |
| Other system slow or returns 5xx | Retried with the same `event_id`. After 5 retries `WEBHOOK_FAILED` is saved. |
| Other system returns 400 | Not retried (our data is wrong). Saved as failed at once. |
| Worker crashes while running a task | With a broker, the task is delivered again (`acks_late`). The `event_id` makes a repeat safe. |
| Broker down at the moment of commit | The error is logged. The status and audit entry are already saved. This is the weak spot, see section 5. |

## 5. For production (design only)
- **Outbox table:** save the event in the same transaction and let another process publish it. This closes the "broker down after commit" gap.
- Alert on `*_FAILED` entries, with a command to replay them.
- Sign webhook requests and keep secrets in a secrets manager.
- Metrics (queue size, retries, failure rate) and email templates.

## 6. What is in this project
Sections 2 to 4 are implemented and can be tried: `employees/signals.py`, `employees/tasks.py`, the `AuditLog` model and
`GET /api/audit-logs/`. Section 5 is design only.

Celery runs in **eager mode** by default (`CELERY_TASK_ALWAYS_EAGER=True`): the same tasks and retry code run inside the
Django process, so no broker is needed to review it. For production, set it to `False`, set `CELERY_BROKER_URL`
(Redis or RabbitMQ) and start a worker with `celery -A config worker -l info`.
