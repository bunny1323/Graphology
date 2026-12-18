# Graphology AI

AI-powered handwriting analysis system using Gemini AI.

## Prerequisites

- Python 3.10+
- Node.js 18+
- npm
- Git

## Clone the Repository

git clone https://github.com/bunny1323/Graphology.git
cd Graphology

##Backend Setup

- Install dependencies:
pip install -r backend/requirements.txt

- Start the backend server:
cd backend
uvicorn main:app --reload

(Backend runs on http://127.0.0.1:8000)


##Frontend Setup
- Install dependencies:
cd frontend
npm install

- Start the frontend:
npm run dev

(Frontend runs on  http://localhost:5173)

## Tech Stack

- FastAPI
- React + Vite
- Gemini AI
- MySQL
- SQLAlchemy

## Environment configuration

The backend uses one MySQL database for users, analyses, and appointments.
Configure either `DATABASE_URL` or all of the `MYSQL_*` variables.

```text
DATABASE_URL=mysql+pymysql://USER:PASSWORD@HOST:3306/DATABASE
```

Or:

```text
MYSQL_HOST=your-mysql-host
MYSQL_PORT=3306
MYSQL_USER=your-mysql-user
MYSQL_PASSWORD=your-mysql-password
MYSQL_DATABASE=your-mysql-database
```

Set the application secrets separately:

```text
JWT_SECRET_KEY=a-long-random-secret-at-least-32-characters
JWT_ALGORITHM=HS256
JWT_EXPIRE_MINUTES=1440
GOOGLE_CLIENT_ID=your-google-client-id
GOOGLE_CLIENT_SECRET=your-google-client-secret
GOOGLE_REDIRECT_URI=https://your-backend.onrender.com/auth/google/callback
FRONTEND_SUCCESS_URL=https://your-frontend.onrender.com/home
FRONTEND_ERROR_URL=https://your-frontend.onrender.com/login?error=auth_failed
CORS_ORIGINS=https://your-frontend.onrender.com
GEMINI_API_KEY=your-gemini-key
OPENAI_API_KEY=your-openai-key
```

For a frontend build on Render, set `VITE_API_URL` to the public backend URL.
Do not commit real credentials or secrets.

## Render deployment

1. Create a MySQL database that accepts connections from the backend host.
2. Create a Render Web Service for the backend with **Root Directory** set to `backend`.
3. Set the build command to `pip install -r requirements.txt`.
4. Set the start command to `uvicorn main:app --host 0.0.0.0 --port $PORT`.
5. Add the MySQL and application environment variables above.
6. Create a Render Static Site for `frontend/` with **Root Directory** set to `frontend`.
7. Set `VITE_API_URL` to the backend URL and add `VITE_API_URL` before building.
8. Set `CORS_ORIGINS` to the exact frontend origin, with no trailing path.
9. Configure the Google OAuth callback in Google Cloud to match `GOOGLE_REDIRECT_URI`.

## Handwriting observation output

`POST /api/analyze` returns schema version `2.0`: an image assessment and exactly
70 evidence-backed handwriting observations. Each observation includes its
controlled value, confidence, assessability, and concise visual evidence.
Features that cannot be evaluated remain `unknown` (or use the feature's
documented `indeterminate` / `not_assessable` value); they are never guessed.
The analysis output describes visible handwriting only and does not produce
personality or psychological conclusions.

The report page displays all observations grouped by category, and the copy
action exports the complete JSON payload. The PDF download and saved history
use the same observation report.

## Product prompt

See [docs/APP_PROMPT.md](docs/APP_PROMPT.md) for the detailed product, design, data, PDF, and acceptance prompt for Graphology AI.
