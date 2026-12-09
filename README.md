# FastAPI Calculator

A calculator web application. FastAPI serves a page with two number inputs
and four buttons. Each button sends the numbers as JSON to a POST endpoint
(/add, /subtract, /multiply, /divide), the server validates them with
Pydantic, runs the operation, and returns the result as JSON, which the page
displays. Invalid input or division by zero returns a 400 with an error
message instead of crashing. The server logs every calculation and error.

The project also has a user and calculation API backed by PostgreSQL
through SQLAlchemy, with Pydantic schemas for validating input and bcrypt for
passwords. Users register and log in through the /register and /login pages,
get a JWT, and use the /dashboard page to browse, read, edit, add, and delete
their own calculations.

## Setup

    python3 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt
    playwright install chromium

## Run

The app needs PostgreSQL, so the easiest way to run everything is Compose:

    docker compose up --build -d

Then open:

- http://localhost:8000/register to create an account
- http://localhost:8000/login to log in
- http://localhost:8000/dashboard to manage your calculations
- http://localhost:8000 for the calculator page
- http://localhost:8000/docs for the API

The token is signed with the JWT_SECRET environment variable. The default is
only for local development, so set your own value anywhere else.

To run without Docker, start only the database with `docker compose up -d db`
and then run `python main.py`.

## API

| Method | Path | What it does |
| --- | --- | --- |
| POST | /users/register | Create a user from UserCreate. Returns a JWT and the user without the password. |
| POST | /users/login | Check an email and password. Returns a JWT and the user, or 401. |
| GET | /calculations | Browse your calculations. |
| GET | /calculations/{id} | Read one of your calculations. |
| PUT | /calculations/{id} | Edit a calculation. The result is computed again. |
| POST | /calculations | Add a calculation. The result is computed and stored. |
| DELETE | /calculations/{id} | Delete a calculation. |

The calculation routes need the token in an `Authorization: Bearer <token>`
header. Tokens expire after 30 minutes. A missing, wrong, or expired token
returns 401. Another user's calculation returns 404, the same as one that does
not exist. Invalid input returns 400 with an error message.

## Front-end pages

- templates/register.html: username, email, password, and confirm password.
  Before sending anything, it checks the username length, the email format,
  that the password is 8 to 72 characters, and that both passwords match.
- templates/login.html: email and password, with an email format check.

Both pages show errors from the server, such as a taken email or wrong
password, and on success store the token in localStorage under `token`.

- templates/dashboard.html: the calculations page. It reads the token from
  localStorage and uses it for every request.
  - Browse: the table lists all of your calculations.
  - Read: View shows one calculation with its result and when it was
    created.
  - Edit: Edit loads the calculation into the form, and saving sends a PUT
    and refreshes the table.
  - Add: fill in two numbers, pick an operation, and add it.
  - Delete: Delete removes that row only.

  Before sending anything, the form checks that both values are numbers, that
  the operation is one of the four types, and that Divide does not have a zero
  divisor. With no token or an invalid one, the page asks you to log in.

### Manual check with OpenAPI

1. Open http://localhost:8000/docs.
2. Use POST /users/register with a username, email, and password.
3. Use POST /users/login with the same email and password, and copy the
   access_token from the response.
4. Click Authorize, paste the token, and close the dialog.
5. Use POST /calculations with a body like
   `{"a": 10, "b": 2, "type": "Divide"}`, then try the other calculation
   routes with the id it returns.

## Tests

The user and calculation tests need PostgreSQL running, so start the
database first:

    docker compose up -d db
    pytest tests/unit tests/integration
    pytest tests/e2e

- Unit tests call the four functions in app/operations directly, check
  password hashing and verification, and check that the user schemas accept
  good input and reject bad emails, short usernames, and short or overlong
  passwords. The calculation tests check that the factory returns the right
  operation for each type, and that CalculationCreate rejects unknown types,
  non-numbers, and a zero divisor for Divide.
- Integration tests send requests to every endpoint through FastAPI's
  TestClient, including decimals, negatives, missing or non-numeric fields,
  and the home page. The user tests save users to the real database and
  check that duplicate usernames and emails are rejected, that only the hash
  is stored, and that an invalid email never reaches the database. The
  calculation tests save one record of each type and check the stored
  result, reject a calculation for a user that does not exist, delete a
  user's calculations along with the user, and keep an invalid type or a
  zero divisor out of the database.
- Route tests call the API through TestClient against the real database:
  register and login returning a valid JWT, duplicate usernames and emails,
  bad input, wrong passwords, missing, fake, and expired tokens, a full add,
  read, edit, and delete flow, browsing only your own calculations, hiding
  another user's calculations, missing ids, and invalid calculations
  returning 400.
- End-to-end tests start the server and use Playwright to fill the inputs,
  click each button, and check what the page shows, including the error for
  dividing by zero and for an empty input. The auth page tests register with
  valid data, log in and use the stored token on /calculations, and check the
  messages for a short password, a bad email, passwords that do not match, a
  taken email, and a wrong password. The dashboard tests add, browse, view,
  edit (and check the change is still there after a reload), and delete
  calculations, and check letters, a zero divisor, a missing or fake token,
  and reading another user's calculation.

Run only the Playwright tests for the dashboard with:

    pytest tests/e2e/test_dashboard.py

## Models

- app/models/user.py: the users table. username and email are unique,
  password_hash holds the bcrypt hash, and created_at is set by the
  database.
- app/schemas/user.py: UserCreate validates new user data. UserRead is what
  gets returned and has no password field.
- app/security.py: hash_password and verify_password.
- app/models/calculation.py: the calculations table with a, b, type,
  result, and user_id. The result is computed once when the calculation is
  created and stored. user_id is a foreign key to users with ON DELETE
  CASCADE.
- app/schemas/calculation.py: CalculationCreate takes a, b, and a type of
  Add, Sub, Multiply, or Divide, and rejects a zero divisor for Divide.
  CalculationRead is what gets returned.
- app/factory.py: CalculationFactory.create takes a type name and returns
  the matching operation class, each with a compute method that uses the
  functions in app/operations.
- app/routes/users.py and app/routes/calculations.py: the API routes.
- app/auth.py: checks login credentials, creates tokens, and reads the token
  on the calculation routes.
- app/routes/pages.py: serves the register, login, and dashboard pages.
- app/database.py: the engine, session, and get_db. The connection string
  comes from DATABASE_URL and defaults to the local Compose database.

## Database with Docker Compose

    docker compose up --build -d

This starts three containers: the calculator on port 8000, PostgreSQL 16 on
port 5432 (user postgres, password postgres, database fastapi_db), and
pgAdmin at http://localhost:5050 (admin@example.com / admin). The database
server is already registered in pgAdmin through pgadmin/servers.json, using
the host name db, which is how containers on the same Compose network reach
each other. pgAdmin asks for the password, postgres, the first time you open
it.

sql/calculations.sql holds the SQL run in pgAdmin's Query Tool: a users
table and a calculations table linked one-to-many by a user_id foreign key
with ON DELETE CASCADE, followed by inserts, selects, a join, an update, and a
delete.

## CI/CD

GitHub Actions runs on every push and pull request to main:

1. test: runs the unit, integration, and end-to-end tests against a
   PostgreSQL service container.
2. security: builds the image and scans it with Trivy, failing on critical
   or high vulnerabilities that have a fix.
3. deploy: on main only, pushes the image to Docker Hub.

Docker Hub: https://hub.docker.com/r/chima765432/is601-m14-python-calculator

    docker pull chima765432/is601-m14-python-calculator:latest

The image needs a database. With the Compose database running, start it with:

    docker run -p 8000:8000 \
      -e DATABASE_URL=postgresql://postgres:postgres@host.docker.internal:5432/fastapi_db \
      chima765432/is601-m14-python-calculator:latest
