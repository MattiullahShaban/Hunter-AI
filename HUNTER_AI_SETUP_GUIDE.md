# Hunter AI — Windows Setup & Run Guide

This guide is for the project snapshot supplied as `hunter-ai.zip` and the PC path:

`C:\Users\shaban\Desktop\hunter-ai`

Follow the stages in order. Do not skip a verification step. If a command fails, stop at that step and keep the complete error message; do not continue to later steps.

## 0. What this project contains

- `backend/`: FastAPI backend (Python), API routes, marketplace/social bots, analyzer, SQLite database.
- `web/`: Next.js + React frontend.
- `backend/requirements.txt`: Python package versions used by this snapshot.
- `.env`: backend configuration at project root. Keep this file private.
- `web/.env.local`: frontend environment settings, including the backend URL.
- `backend/data/hunter.db`: SQLite database (created/used by the backend).

The project snapshot's main API routes are:

- `GET http://127.0.0.1:8000/api/health`
- `GET http://127.0.0.1:8000/api/categories`
- `GET http://127.0.0.1:8000/docs`

The frontend uses `NEXT_PUBLIC_API_URL` from `web/.env.local` and defaults to `http://127.0.0.1:8000`.

## 1. Important safety rules

1. Do not delete or edit application source files while setting up Python.
2. Do not delete `.env` or replace it with `.env.example` if `.env` already exists.
3. Do not share `.env` or `web/.env.local`; they can contain API credentials. If real credentials were included in a ZIP shared publicly or with an untrusted person, revoke/rotate those keys.
4. Do not copy another PC's `.venv` or `web/node_modules` to this PC. They are machine-specific/generated folders and should be recreated locally.
5. Use `http://localhost:3000` for the frontend and `http://127.0.0.1:8000` for the backend during local development.

## 2. Check the project folder

Open PowerShell and run:

```powershell
cd C:\Users\shaban\Desktop\hunter-ai
Get-Location
Test-Path .\backend\requirements.txt
Test-Path .\web\package.json
Test-Path .\.env
Test-Path .\web\.env.local
```

Expected: `Get-Location` shows `C:\Users\shaban\Desktop\hunter-ai`, and all four `Test-Path` commands return `True`.

If any required file returns `False`, stop and check that the ZIP was extracted correctly.

## 3. Install/check Python 3.12 (64-bit)

The previous setup used Python 3.14.11. In the supplied project snapshot, the saved virtual-environment files were built for Python 3.12, and the pinned `orjson==3.10.16` and `pydantic==2.11.3` dependencies failed to build in the Python 3.14 environment. Use Python 3.12 (64-bit) for this setup.

Install a current Python 3.12.x Windows installer (64-bit) from the official Python website. During installation, enable **Add python.exe to PATH**. The Python Launcher (`py`) is optional; this PC previously did not recognize `py`.

After installation, close PowerShell and open a new PowerShell window. Check:

```powershell
python --version
where.exe python
```

If `python --version` still shows 3.14 or the Microsoft Store alias, locate Python 3.12 with this command:

```powershell
Get-ChildItem "$env:LOCALAPPDATA\Programs\Python" -Directory
```

If the folder `Python312` exists, check its interpreter directly:

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" --version
```

Expected: `Python 3.12.x`. If Python was installed to a custom location, use that exact `python.exe` path in the commands below instead of the example path.

**Stop here if Python 3.12 cannot be verified.**

## 4. Recreate the backend virtual environment

Run these commands from the project root. First, make sure the Python 3.12 executable works using the exact path confirmed in Stage 3.

If it is installed in the default per-user location:

```powershell
cd C:\Users\shaban\Desktop\hunter-ai
if (Test-Path .\.venv) { Remove-Item -Recurse -Force .\.venv }
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m venv .venv
```

Activate it:

```powershell
.\.venv\Scripts\Activate.ps1
```

Check the active interpreter:

```powershell
python --version
python -c "import sys; print(sys.executable)"
```

Expected: Python 3.12.x, and the executable path ends in `hunter-ai\.venv\Scripts\python.exe`.

If PowerShell blocks activation, do not change the machine-wide execution policy. For this terminal only, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## 5. Install backend dependencies

With `(.venv)` visible in the PowerShell prompt, run:

```powershell
python -m pip install --upgrade pip
python -m pip install -r .\backend\requirements.txt
```

Verify the key packages:

```powershell
python -m pip show fastapi uvicorn pydantic pydantic-core orjson
```

Verify Uvicorn can be imported:

```powershell
python -m uvicorn --version
```

Expected: package details are displayed and the Uvicorn version is shown. If pip reports a wheel/build error, stop and save the complete output. Do not try random package upgrades or remove pinned versions.

## 6. Check backend environment configuration

The backend reads the root `.env` file (or `backend/.env`), not `web/.env.local`.

Open the existing root file:

`C:\Users\shaban\Desktop\hunter-ai\.env`

For a basic local run, these settings should be present (keep any existing valid API credentials; do not paste secrets into chat):

```env
HUNTER_API_HOST=127.0.0.1
HUNTER_API_PORT=8000
DATABASE_URL=
CORS_ORIGINS=http://localhost:3000
DARAZ_DOMAIN=www.daraz.pk
YOUTUBE_API_KEY=
```

Notes:

- `DATABASE_URL=` left blank makes the backend use `backend/data/hunter.db` automatically.
- Daraz, PriceOye, and Google News are the project's intended no-key starter sources in the supplied README. Optional API credentials can be configured later.
- Do not add credentials unless you own them and know what they are for.
- If the root `.env` already has other settings, preserve them. Only correct the listed values if they are missing or wrong.

## 7. Check frontend environment configuration

Open:

`C:\Users\shaban\Desktop\hunter-ai\web\.env.local`

Make sure this line exists exactly once:

```env
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
```

This variable is read by the Next.js frontend. It is not the backend's `.env` file.

## 8. Check Node.js and install frontend packages

Open a new PowerShell terminal and run:

```powershell
node --version
npm --version
```

Use a supported Node.js LTS release (Node 20 LTS is a suitable choice for this Next.js 15 project). If `node` or `npm` is not recognized, install Node.js LTS from the official Node.js website, then reopen PowerShell and check again.

Install frontend dependencies:

```powershell
cd C:\Users\shaban\Desktop\hunter-ai\web
npm install
```

If `npm install` fails, stop and keep the complete error. Do not delete `package-lock.json` or change dependency versions as a first attempt.

## 9. Start the backend — Terminal 1

Open PowerShell window 1:

```powershell
cd C:\Users\shaban\Desktop\hunter-ai
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --app-dir backend --reload
```

Keep this terminal open. Expected message includes:

`Uvicorn running on http://127.0.0.1:8000`

Do not start the frontend until the backend has started without a traceback.

## 10. Verify backend before starting frontend

In Chrome, open these URLs one by one:

1. `http://127.0.0.1:8000/api/health` — expected JSON: `{"status":"ok","service":"hunter-ai"}`
2. `http://127.0.0.1:8000/api/categories` — expected JSON array with categories including electronics, fashion, home_garden, beauty, sports, toys, automotive, health, kitchen, and pets.
3. `http://127.0.0.1:8000/docs` — expected FastAPI Swagger documentation page.

If any URL fails or returns an error, stop. Copy the URL and the full error/response, and check the red text in Terminal 1. Do not continue to the frontend until health and categories work.

## 11. Start the frontend — Terminal 2

Open a second PowerShell window (leave Terminal 1 running):

```powershell
cd C:\Users\shaban\Desktop\hunter-ai\web
npm run dev
```

Expected message includes a local URL such as:

`http://localhost:3000`

Keep Terminal 2 open.

## 12. Open and test the application

Open:

`http://localhost:3000`

Expected initial result: Hunter AI dashboard loads and the Category dropdown is populated from `/api/categories`.

Only after the categories appear, test **Launch hunt**. A hunt can take time because marketplace/social sources are external services. Check source status badges and the hunt status before assuming the UI is broken.

## 13. Normal startup after the first successful setup

Every time you want to run Hunter AI:

**Terminal 1 — backend**

```powershell
cd C:\Users\shaban\Desktop\hunter-ai
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --app-dir backend --reload
```

**Terminal 2 — frontend**

```powershell
cd C:\Users\shaban\Desktop\hunter-ai\web
npm run dev
```

Open `http://localhost:3000`.

To stop either service, press `Ctrl+C` in its terminal.

## 14. Troubleshooting map

| Error / symptom | Meaning | First check |
|---|---|---|
| `No Python at C:\Users\hp\...` | Old `.venv` points to the previous Windows account's Python | Recreate `.venv` using this PC's Python 3.12 |
| `py is not recognized` | Python Launcher is not installed/on PATH | Use the full path to Python 3.12 `python.exe` |
| `Python was not found` and path is `WindowsApps` | Microsoft Store execution alias, not a working Python installation | Install Python 3.12 and verify its real executable |
| `Failed to build ... orjson, pydantic-core` | Current Python/package wheel compatibility problem | Use Python 3.12 and reinstall pinned requirements in a fresh `.venv` |
| `No module named uvicorn` | Backend dependencies did not install into the active environment | Activate `.venv`, install requirements, run `python -m uvicorn --version` |
| `/api/health` cannot open | Backend did not start, wrong port, or startup exception | Read Terminal 1 traceback and verify port 8000 |
| Health works but categories fail | Backend route/runtime issue | Open `/api/categories` and inspect Terminal 1 output |
| API works in browser but frontend says `Failed to fetch` | Frontend API URL or CORS origin mismatch | Check `web/.env.local` and root `.env`; restart both services after edits |
| Category dropdown empty | Frontend did not receive category API response | Verify `/api/categories` first; then inspect browser Console and Terminal 2 |
| Port 8000 already in use | Another process is using the backend port | Stop the old backend terminal or identify the process before changing ports |
| `npm` or `node` not recognized | Node.js is missing or PATH not refreshed | Install Node.js LTS and reopen PowerShell |

## 15. Files and what they do (do not edit these for initial setup)

### Project root

- `.env`: backend configuration and optional API credentials.
- `.env.example`: template only; safe reference for variable names, not a replacement for a populated `.env`.
- `package.json`: convenience scripts for running/installing parts of the project.
- `README.md`: short project overview and original setup notes.

### Backend

- `backend/requirements.txt`: pinned Python dependencies. Install this file; do not manually install packages one by one.
- `backend/app/main.py`: creates the FastAPI application, CORS middleware, API router, and database startup lifecycle.
- `backend/app/api/routes.py`: health, categories, hunt creation/list/detail, and Excel download endpoints.
- `backend/app/core/config.py`: reads environment variables and configures database/CORS/source settings.
- `backend/app/db/session.py`: creates the SQLite async engine/session and initializes tables.
- `backend/app/db/models.py`: database table definitions.
- `backend/app/models/schemas.py`: categories and request/response data models.
- `backend/app/services/orchestrator.py`: coordinates marketplace/social bots, stores hunt results, and builds API responses.
- `backend/app/bots/marketplace/`: marketplace collectors (including Daraz and PriceOye).
- `backend/app/bots/social/`: social/news collectors.
- `backend/app/bots/analyzer/`: product ranking and Excel export.
- `backend/data/`: local database and generated data.

### Frontend

- `web/package.json`: Next.js/React dependencies and npm scripts.
- `web/.env.local`: frontend API base URL.
- `web/src/lib/api.ts`: frontend HTTP calls to the backend API.
- `web/src/app/page.tsx`: dashboard, category dropdown, hunt launch, status, and results.
- `web/src/app/layout.tsx`: root page layout and metadata.
- `web/src/app/globals.css`: global styling.

For the initial repair, no application source-code line needs to be changed. First make the environment and the two servers run, then debug any remaining application-level issue using the exact error.

## 16. What to send if a step fails

Send only:

1. The stage number from this guide.
2. The exact command you ran.
3. The complete error text (or a screenshot showing it).
4. Whether the terminal prompt shows `(.venv)` when running backend commands.

Do not send `.env` contents, passwords, API keys, access tokens, or other secrets.
