# Task 3: AI Usage Report

## 1. Which AI tools did I use?
- **Gemini**: first, to understand the assessment requirements, and then to design the prompt I gave Claude.
  I discussed what the tasks were asking before any code was written.
- **Claude**: as a sounding board for architecture and core logic, and to draft the Django/DRF code and the documentation.

## 2. Prompts I used

**Prompt 1 (project brief, designed with Gemini, shortened):**
> "You are a senior Django backend engineer and technical architect. Read the attached assessment and implement all
> required features with Python, Django and DRF (including Celery if required). Apply query optimization in the
> present code. Do NOT implement Redis caching yet and do not force unit tests I won't claim. Follow clean project
> structure, `.env.example`, `requirements.txt`. Give me a plan first, then the code, then a README written for
> me as a developer, and package everything as a ZIP."

The next prompts are follow-up questions I asked Claude after the code was generated, to understand it (paraphrased from my conversation):

**Prompt 2: why a broker is not used.** "Can you explain why there is no broker?" I learned that a broker is the waiting line between Django and a
separate Celery worker, and that eager mode runs the same tasks inside Django. I decided to keep eager mode and list the broker under "one more day".

**Prompt 3: why custom exception handling.** "Django and DRF already have error handling, so why `exceptions.py`?" I chose to remove the custom file and
rely on DRF's built-in handling, so I can explain each error response myself.

**Prompt 4: signals versus a service file.** "Why not use `signals.py`, and why `services.py` and `tasks.py`?" I had used signals before and
understand them better, so I switched the inactive-employee logic to signals. `tasks.py` stays because Celery tasks need their own functions.

**Prompt 5: settings I did not understand.** I asked for the HR email, webhook URL, webhook timeout, email backend and
`CELERY_TASK_ALWAYS_EAGER` settings to be explained step by step until I could describe each one in my own words.

## 3. Where AI helped
- Breaking the assessment into tasks and writing the prompt (Gemini).
- Proposing a clean structure (models → serializers → viewsets → signals → tasks) and the DRF features that map
  directly to the requirements (validation, pagination, search, ordering).
- Explaining *why* decisions are made (audit log inside the transaction, email queued after the commit, idempotency
  key, retrying only temporary errors), so I could learn the concepts and not only copy code.
- Drafting the design document and README, which I then reviewed against the running project.

## 4. Where AI was wrong, or where I overruled it
- **Celery eager-mode setting (a real bug):** the first generated settings had `CELERY_TASK_EAGER_PROPAGATES = True`.
  With the "notify external system" retry logic, the very first failed attempt escaped as an error, so the retries
  never ran. It was found by calling the endpoint with an unreachable webhook URL and reading the `runserver` logs.
  Setting it to `False` fixed it: the logs then show all 6 attempts followed by a `WEBHOOK_FAILED` audit entry.
- **Authentication I did not need:** the AI added token authentication, but the assessment does not ask for it. I
  noticed this, had it removed, and listed authentication under "one more day".
- **Browsable API switched off without telling me:** the AI set the API to JSON only, because token login did not
  work in a browser. When I questioned it, the reason turned out to be the authentication I did not need. With authentication removed, the browsable page is back on.
- **More structure than I could explain:** a custom error handler and a separate services file were generated. I chose the simpler, more familiar
  options (DRF's default errors and Django signals).
- **Setup order (my own mistake on my laptop):** I ran `createsuperuser` before `migrate` and got a "no such table" error, because the database tables did not exist yet. Running `migrate` first fixed it. The README lists the steps in the right order.

## 5. How I verified AI-generated code
I did not rely on unit tests. I verified by running the app and observing real behaviour:
1. **Server logs:** watched `python manage.py runserver` output for errors, warnings, the printed email and the retry log lines.
2. **Postman and the browser:** tested every endpoint, including failure cases (bad input, duplicate email, unknown ID, malformed JSON).
3. **Serializer output:** inspected the actual JSON (field names, string salary, status values, pagination keys, error structure) against what I expected.
4. **Audit endpoint:** `GET /api/audit-logs/` confirmed what the inactive-employee workflow really did.

## 6. If I had one more day
- **Authentication** (JWT with roles and permissions)
- **Message broker** (Redis or RabbitMQ) between Django and Celery, plus a separate Celery worker, so email and webhook tasks run in the background and survive restarts
- **Redis caching** for faster data retrieval
- **Gunicorn** as the production WSGI server instead of the development server
- **WhiteNoise** for clean static-file handling
- **Dockerize** the application
- Push the final code to **GitHub** and deploy it live on **Render.com**
- Build a **dashboard** (counts by department and status, recent audit events)
- Add **API documentation** (OpenAPI/Swagger)
- Add **django-silk** to profile requests and SQL queries and measure the query optimisation
