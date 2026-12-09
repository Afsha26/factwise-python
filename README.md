# FACTWISE Team Project Planner

A local Django REST API for managing users, teams, project boards, tasks, task
statuses, and board exports. Application records are stored in JSON files rather
than in Django models or a relational database.

![Python](https://img.shields.io/badge/Python-3.14-blue?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-6.1.4-green?logo=django&logoColor=white)
![Storage](https://img.shields.io/badge/Storage-JSON-orange)

## Key Features

| Feature | Description |
|---|---|
| User management | Create, list, describe, update, and find teams for users |
| Team management | Create, update, describe, list, and manage team members |
| Project boards | Create boards, list OPEN boards, close boards, and export reports |
| Task management | Add tasks and update task status |
| JSON persistence | Store application records in local JSON files |
| REST API | Expose all 18 business operations through Django routes |

## Technology Stack

- **Python**
- **Django 6.1.4**
- `unittest`
- JSON file storage
- Windows PowerShell

Dependencies are listed in `requirements.txt`.

## Project Structure

```text
factwise-python/
├── config/                 # Django settings and top-level URLs
├── planner/
│   ├── views.py            # Django HTTP handlers
│   ├── urls.py             # /api/* route definitions
│   └── tests.py            # Django API tests
├── implementations/
│   ├── user.py             # User business logic
│   ├── team.py             # Team business logic
│   └── project_board.py    # Board and task business logic
├── db/
│   ├── users.json
│   ├── teams.json
│   ├── boards.json
│   └── tasks.json
├── tests/
│   ├── test_user.py
│   ├── test_team.py
│   ├── test_storage.py
│   └── test_project_board.py
├── out/                    # Exported board text reports
├── storage.py              # JSON read/write helpers
├── manage.py
├── requirements.txt
├── user_base.py
├── team_base.py
├── project_board_base.py
└── README.md
```

## Architecture

```mermaid
flowchart LR
    A[Client: Postman or Hoppscotch] --> B[Django API]
    B --> C[Business Logic]
    C --> D[JSON Storage]
```

`config/urls.py` sends `/api/*` requests to `planner/urls.py`. Views in
`planner/views.py` call classes in `implementations/`. `storage.py` reads and
writes the four JSON files under `db/`.

Board exports are text files written to `out/`.

### System Architecture Diagram

![FACTWISE Team Project Planner Architecture](docs/architecture.png)

## API Endpoints

The API base URL is `http://127.0.0.1:8000/api/`.

### User APIs

| Method | Route | Purpose |
|---|---|---|
| `POST` | `/api/users/` | Create a user |
| `GET` | `/api/users/` | List users |
| `GET` | `/api/users/<user_id>/` | Describe a user |
| `PUT` | `/api/users/<user_id>/` | Update a user's display name |
| `GET` | `/api/users/<user_id>/teams/` | List a user's teams |

### Team APIs

| Method | Route | Purpose |
|---|---|---|
| `POST` | `/api/teams/` | Create a team |
| `GET` | `/api/teams/` | List teams |
| `GET` | `/api/teams/<team_id>/` | Describe a team |
| `PUT` | `/api/teams/<team_id>/` | Update a team |
| `POST` | `/api/teams/<team_id>/users/` | Add users |
| `DELETE` | `/api/teams/<team_id>/users/` | Remove users |
| `GET` | `/api/teams/<team_id>/users/` | List team users |

### Project Board and Task APIs

| Method | Route | Purpose |
|---|---|---|
| `POST` | `/api/boards/` | Create a board |
| `POST` | `/api/boards/<board_id>/close/` | Close a board |
| `POST` | `/api/tasks/` | Add a task |
| `PUT` | `/api/tasks/<task_id>/status/` | Update task status |
| `GET` | `/api/teams/<team_id>/boards/` | List OPEN boards |
| `POST` | `/api/boards/<board_id>/export/` | Export a board report |

Creation endpoints return `201 Created`. Other successful operations normally
return `200 OK`. Errors use a JSON body such as:

```json
{
  "error": "<error description>"
}
```

### Example POST Request

Create a user:

```powershell
POST http://127.0.0.1:8000/api/users/
Content-Type: application/json
```

```json
{
  "name": "alice",
  "display_name": "Alice"
}
```

## Getting Started

Open Windows PowerShell in the project folder.

```powershell
Set-Location D:\Development\GITHUB\factwise-python
python -m venv venv
& .\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py check
```

If PowerShell blocks virtual environment activation:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
& .\venv\Scripts\Activate.ps1
```

## Running the Server

From the activated project environment:

```powershell
python manage.py runserver
```

Keep the terminal open while testing.

- Server: `http://127.0.0.1:8000/`
- API base: `http://127.0.0.1:8000/api/`
- Health endpoint: `http://127.0.0.1:8000/api/health/`

Stop the server with `Ctrl+C`.

If port `8000` is occupied:

```powershell
python manage.py runserver 127.0.0.1:8001
```

## API Testing

Use **Postman** or **Hoppscotch** to test the FACTWISE REST APIs.

Follow the beginner-friendly **[API Testing Guide (PDF)](docs/FACTWISE_Backend_API_Testing_Guide.pdf)** for step-by-step instructions on:

- Starting the Django development server.
- Configuring API requests and the local base URL.
- Using HTTP methods (GET, POST, PUT, DELETE).
- Sending JSON request bodies and headers.
- Testing endpoints in the correct sequence.
- Checking HTTP status codes and API responses.

**API Testing Tools:**
- [Postman](https://www.postman.com/) – Desktop API testing tool.
- [Hoppscotch](https://hoppscotch.io/) – Browser-based API testing tool.

## Running Tests

Run complete standard unittest discovery:

```powershell
python -m unittest discover -v
```

Run the Django API tests:

```powershell
python manage.py test planner.tests.UserApiTests planner.tests.TeamApiTests planner.tests.ProjectBoardApiTests -v 1
```

Run Django system checks:

```powershell
python manage.py check
```

### Verified Results

- Standard unittest discovery: **111 tests passed**
- Django API tests: **30 tests passed**
- Django system check: **no issues**

API tests use temporary storage and temporary export directories, so they do
not intentionally modify project JSON records or create test exports in `out/`.

## Important Notes

- Application records use local JSON files, not Django ORM models.
- API calls can modify files in `db/`.
- The local API routes are currently unauthenticated.
- Unsafe Stage A-C routes use `@csrf_exempt` because no CSRF/session flow is
  implemented; this is not intended as production security.
