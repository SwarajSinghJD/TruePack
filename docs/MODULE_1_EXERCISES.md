# Module 1 exercises

## Trace a request through the API

1. Run both servers using the README. Use PowerShell to call the proxied health URL and inspect its response.

   ```powershell
   Invoke-RestMethod http://127.0.0.1:5173/api/v1/health/
   ```

2. Follow the Vite proxy definition, the Django URL resolver, and the DRF `HealthView` until you reach `cursor.execute("SELECT 1")`. Explain which part selected the view and which part checked PostgreSQL.
3. Open Swagger at `http://127.0.0.1:5173/api/v1/docs/`. Try `GET /api/v1/health/` and, in a fresh browser session, `GET /api/v1/auth/profile/`. Compare the HTTP status and response body.

## Trace a browser session

1. Open browser developer tools and keep the Network tab visible. Register, then sign in through React. Follow the CSRF bootstrap request and `X-CSRFToken` header on login. Inspect the cookies’ flags without copying their values.
2. Edit your city in your profile and refresh. Sign out, then go directly to `/profile`. Explain the distinction between knowing your identity and checking your right to edit a particular account.
3. With Django and Vite running, request a password reset. Open the link from the Django terminal, choose a new password, and sign in with it. An account registered solely for local exercises works well.

## Compare a migration and an ORM query with SQL

From the repository root, inspect applied migrations and the SQL for the custom user’s initial migration.

```powershell
.\.venv\Scripts\python.exe backend/manage.py showmigrations accounts
.\.venv\Scripts\python.exe backend/manage.py sqlmigrate accounts 0001
.\.venv\Scripts\python.exe backend/manage.py shell
```

In the Django shell, construct a query and inspect its SQL and parameters.

```python
from django.contrib.auth import get_user_model

users_in_pune = get_user_model().objects.filter(city="Pune").values("username", "city")
print(users_in_pune.query.sql_with_params())
list(users_in_pune)
```

In DBeaver, connect to `petstop_dev` as `petstop_app` and run the equivalent read-only queries.

```sql
SELECT username, city
FROM accounts_user
WHERE city = 'Pune';

SELECT app, name, applied
FROM django_migrations
WHERE app = 'accounts'
ORDER BY applied;
```

## Inspect authorization

Use Django Admin as a local superuser to assign the Moderators group to a test account. Sign in as that account through React and open the proxied Swagger UI. Exercise `GET /api/v1/auth/moderation/` and `GET /api/v1/auth/administration/`. Compare the statuses, then locate the tests which check the same decisions. Run the authorization and authentication suite directly.

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests/test_authorization.py backend/tests/test_authentication.py -q
```
