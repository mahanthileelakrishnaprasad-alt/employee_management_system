# Employee Management System (Django + DRF)

A REST API to manage employees, plus a working "employee becomes inactive" workflow
(email, audit log, notify another system, retries) built with Celery.

**Files to read:** this README (setup + usage) · [`docs/DESIGN.md`](docs/DESIGN.md) (Task 2 design) · [`docs/AI_USAGE_REPORT.md`](docs/AI_USAGE_REPORT.md) (Task 3)

## What it does
- **CRUD:** create, update (PUT/PATCH), delete, get one, get all employees.
- **Validation:** name (at least 2 characters), email (valid and unique), department (not blank), salary (more than 0), status (`ACTIVE` or `INACTIVE`).
- **Errors:** DRF's built-in handling with the right status codes (400, 404, 405).
- **Storage:** SQLite file (`db.sqlite3`), so data stays after a restart.
- **All five bonus items:** search by name, pagination, sorting, logging, filter by department.
- **Query optimisation:** the list endpoint reads only the columns it returns.

**Why Django REST Framework?** It gives validation (serializers), CRUD with correct status codes (viewsets),
pagination, search, ordering and database migrations in a standard way, and it works well with Celery. It is also the stack I know best.

## Run it
Needs Python 3.10 or newer. Open a terminal in the folder that contains `manage.py`.

**Windows**
```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py seed_employees
python manage.py runserver
```
**macOS / Linux**
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py seed_employees
python manage.py runserver
```
`seed_employees` adds 12 sample employees so there is data straight away. No Redis, broker or worker is needed.
Logs appear in the terminal and in `logs/app.log`.

Open **http://127.0.0.1:8000/api/** in a browser, or call the URLs from Postman.

## Screenshots
**API root:** links to the two endpoints.
![API root](docs/screenshots/1-api-root.png)

**Employee list:** 12 employees, paginated (`count`, `next`, `results`). Salary is a string to avoid rounding errors. Employee 1 is `INACTIVE` because I tested the workflow on them.
![Employee list](docs/screenshots/2-employee-list.png)

**Audit logs:** what the workflow did when employee 1 became inactive: the email went to the employee and HR, and the webhook step was skipped because no URL is set.
![Audit logs](docs/screenshots/3-audit-logs.png)

## API
| Method | URL | What it does | Success |
|---|---|---|---|
| POST | `/api/employees/` | Create | 201 |
| GET | `/api/employees/` | List (search, filter, sort, pages) | 200 |
| GET | `/api/employees/{id}/` | Get one | 200 |
| PUT / PATCH | `/api/employees/{id}/` | Update (all fields / some fields) | 200 |
| DELETE | `/api/employees/{id}/` | Delete | 204 |
| GET | `/api/audit-logs/` | Audit history (`?employee_id=1` to filter) | 200 |

**Create example** (`status` is optional and defaults to `ACTIVE`):
```json
{"name": "Asha Verma", "email": "asha@example.com", "department": "Engineering", "salary": "75000"}
```

**List options:** `?search=john` · `?department=engineering` · `?status=inactive` · `?ordering=-salary` · `?page=2&page_size=5`
(they can be combined; default page size is 10, maximum 100).

**Errors** (standard DRF responses):
- Bad input → `400` `{"name": ["Name must be at least 2 characters long."]}`
- Duplicate email → `400` `{"email": ["An employee with this email already exists."]}`
- Unknown employee → `404` `{"detail": "No Employee matches the given query."}`

## When an employee becomes inactive
Send `PATCH /api/employees/1/` with `{"status": "INACTIVE"}`. Then:
1. The email is printed in the terminal (the email backend is the console, so nothing is really sent). It is addressed to the employee and to `HR_NOTIFICATION_EMAIL`.
2. An audit log entry is saved. See `GET /api/audit-logs/?employee_id=1`.
3. The other system is notified with a POST to `INACTIVE_WEBHOOK_URL` (leave it blank in `.env` to skip; a free https://webhook.site address works for testing).
4. If that call fails, it is retried up to 5 times, waiting longer each time (5, 10, 20, 40, 80 seconds). If it still fails, `WEBHOOK_FAILED` is saved in the audit log.

Only a change from ACTIVE to INACTIVE starts this. Details and reasons are in [`docs/DESIGN.md`](docs/DESIGN.md).

## Answers to the assessment questions

**Which AI tools did I use, and how?**
I used AI as a **conceptual sounding board**, not only as a code generator. Before implementing each part I discussed the
functions, the core logic and the architecture in depth (why a serializer validates input, why the audit log is saved inside
the transaction while the email is queued after it, how retries work) so I could understand every piece of the code.
I also made my own decisions: I removed authentication and a custom error handler the assessment did not ask for, and chose
Django signals because I know them well. See [`docs/AI_USAGE_REPORT.md`](docs/AI_USAGE_REPORT.md).

**How did I verify the code and catch errors?**
I did not use unit tests. I:
1. watched the `runserver` **server logs** for errors,
2. tested the endpoints in **Postman** and the browser (good and bad requests),
3. checked the **serializer output** (JSON fields, types and structure) against what I expected.

**What would I improve with one more day?**
Celery and query optimisation are already done. With one more day I would add:
- **authentication** (JWT with roles and permissions),
- a **message broker** (Redis or RabbitMQ) and a Celery worker, so emails and webhooks run in the background and survive restarts,
- **Redis caching** for faster reads,
- **Gunicorn** instead of the development server, and **WhiteNoise** for static files,
- **Docker**, then push to **GitHub** and deploy on **Render.com**,
- a **dashboard** (counts by department and status, recent audit events),
- **API documentation** (Swagger/OpenAPI),
- **django-silk** to measure queries, so the optimisation is proven and not assumed.

## Good to know
- **No authentication:** the assessment does not ask for it, so anyone who can reach the API can use it. It is the first improvement above.
- **No broker:** Celery runs in "eager" mode (`CELERY_TASK_ALWAYS_EAGER=True` in `.env`), so tasks run inside the Django process and the project runs with `runserver` alone. For production, set it to `False`, set `CELERY_BROKER_URL`, and start a worker. No code change is needed.
- **Default errors:** in the very rare case of two requests saving the same email at the same instant, the client would get a 500. The serializer already blocks duplicates in normal use.
- Creating an employee who is already INACTIVE does not start the workflow.
- I tested the default (eager) mode. I did not run a separate worker with a real broker.
- SQLite is used for simplicity; PostgreSQL only needs a change to the `DATABASES` setting.

## Project layout
```
config/            settings, urls, celery setup
employees/
  models.py        Employee and AuditLog tables
  serializers.py   validation rules
  views.py         the endpoints
  signals.py       notices ACTIVE → INACTIVE, saves the audit log, queues the tasks
  tasks.py         Celery tasks: send email, notify other system (with retries)
  management/commands/seed_employees.py   sample data
docs/              DESIGN.md, AI_USAGE_REPORT.md, screenshots/
```
