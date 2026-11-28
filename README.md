# Vamsi Krishna — Premium Full Stack Portfolio

A responsive React + Vite portfolio with a Flask REST API, PostgreSQL/Supabase persistence, SMTP notifications, and password-protected recruiter inbox.

## Contents
- `frontend/` React website, theme toggle, animated sections, project gallery, contact form, admin inbox
- `frontend/public/images/` supplied original profile photo (you can replace or add images)
- `backend/` Flask API, SQLAlchemy models, SMTP and admin authentication

## Important: rotate leaked credentials first
The database and Gmail credentials pasted into the chat are **not** bundled in this ZIP. Revoke the exposed Gmail app password and rotate your Supabase database password before use. Create new secrets and never commit your `.env` file. The `ADMIN_PASSWORD` should be a unique random 16+ character password.

## Local setup (Windows PowerShell)

### Backend
```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```
Edit `backend/.env` and add your **new** DB password, Gmail app password, admin password and secret key. To test without Supabase, set `DATABASE_URL=sqlite:///portfolio.db`.

Initialize database and run:
```powershell
flask --app app init-db
python app.py
```
Backend: http://localhost:5000/api/health

### Frontend (second terminal)
```powershell
cd frontend
npm install
npm run dev
```
Website: http://localhost:5173

The frontend's Vite proxy forwards `/api` to Flask locally. The contact form will save messages even when SMTP isn't configured, but email notifications will not send until valid SMTP credentials are provided. Open the Admin link in the footer and sign in with `ADMIN_PASSWORD` to see stored enquiries. Reply by email from the inbox.

## Deployment

### Frontend: GitHub Pages
1. Deploy the `frontend/` project with `GITHUB_PAGES=true` when building: `GITHUB_PAGES=true npm run build` (PowerShell: `$env:GITHUB_PAGES='true'; npm run build`).
2. Host the resulting `frontend/dist/` at `https://b-vamsi.github.io/portfolio/`.
3. Set `VITE_API_URL=https://YOUR-DEPLOYED-BACKEND` at **build time**. The backend must be publicly deployed over HTTPS for contact submissions to work from GitHub Pages. A backend running on your laptop is not reachable by public visitors.
4. For a GitHub Actions Pages workflow, configure `VITE_API_URL` in repository variables and use a build workflow that publishes `frontend/dist`.

### Backend: persistent Flask hosting
Deploy `backend/` to a service supporting Python web servers (for example, a managed Python web host). Start with `gunicorn app:app` and set the new credentials as environment variables in the hosting dashboard. Run `flask --app app init-db` once as a release/migration step. Set `ALLOWED_ORIGINS=https://b-vamsi.github.io` (origin only, without `/portfolio/`). Ensure Supabase connection pool limits are respected.

**Production notes:** This starter has per-process in-memory rate limiting; use an edge WAF or Redis-based limiter for multiple workers. For high traffic use database migrations, monitoring, anti-spam CAPTCHA, and an email queue. Avoid logging contact message bodies. Enforce HTTPS, rotate credentials, and configure Supabase SSL requirements as appropriate. Admin sessions expire after one hour. Public portfolio projects do not link to confidential employer repositories.

## Project assets
Eight original conceptual SVG project covers are included in `frontend/public/images/projects/` and displayed on the project cards. The covers are illustrations, not actual screenshots. The artwork also uses CSS gradients and icons (not screenshots of employer products). Replace these with authorized project screenshots if available. The supplied profile photo is in `frontend/public/images/vamsi-original.webp`.

## API
- `GET /api/health`
- `POST /api/contact` with JSON `{name,email,company,subject,message}`
- `POST /api/admin/login` with `{password}`
- `GET /api/admin/messages` with `Authorization: Bearer <token>`
- `PATCH /api/admin/messages/<id>` with `{status: "read"}` (requires bearer token)

## Resume
The supplied resume is included at `frontend/public/resume.pdf` and linked from the hero. Review it for accuracy and personal information before publishing.

## Updated portrait edition
The hero and About images are AI-styled portraits based on the supplied photo. The unmodified latest source photo is retained in frontend/public/images/vamsi-original.webp. Private .env files and installed dependencies are excluded. Reuse your local configuration privately; for a quick local database test set DATABASE_URL=sqlite:///portfolio.db.

## Neon workstation update
The hero uses a cropped AI-styled workstation portrait with live React text and buttons beside it. The original and About portraits are retained.

### Portfolio FAQ assistant
The floating Ask me widget answers public resume questions locally, with quick topics and typed questions. No API key, backend request or chat persistence is needed. Edit `frontend/src/PortfolioChat.jsx` to change the answers. The phone number is taken from the supplied resume; confirm you want it publicly visible before deployment. New hero and About images are AI-styled portraits; the latest original photo is retained separately. Existing backend and contact configuration are unchanged.

Mobile update: responsive navigation, stacked hero and contact form, touch-friendly controls and viewport-aware chatbot. Public email links open Gmail compose.

## Mobile layout update
Responsive overrides for phones and tablets; public email links open Gmail compose. Visitors without Gmail can use the contact form.
