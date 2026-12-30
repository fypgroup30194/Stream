# AetherStream — Premium Streaming Catalogue UI

A dark, HBO Max-inspired discovery interface built with Streamlit, SQLite and FastAPI. It is an independent product identity and is not affiliated with HBO, Warner Bros. Discovery, Netflix or other studios.

## Included

- Premium dark-purple / midnight interface with responsive hero and title shelves
- Search, genre filters, Movies and Series pages
- Title detail pages, cast/director metadata, season/episode listings and official-trailer search links
- Local account sign-up/sign-in using bcrypt; existing password hashes are preserved
- Multiple viewer profiles, kids-profile flag, watchlist and viewing-history views
- Admin Studio for adding and deleting catalogue entries
- SQLite schema migration with a pre-migration backup and foreign-key enforcement
- Image URL validation with local SVG fallbacks
- FastAPI cookie/session API (`auth_api.py`) for deployments that use the API authentication flow
- Admin promotion utility without a hard-coded default administrator password

## Run locally

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python seed_catalogue.py
streamlit run app.py
```

The demo catalogue is seeded only when the `titles` table is empty. Existing users, password hashes, profiles, watchlists and title records are not overwritten. The seed contains real title names and metadata, but uses local fallback artwork; add verified/licensed poster and backdrop URLs through the database or a future metadata provider integration.

## Administrator access

Create a normal account in the app, then promote it from the project directory:

```bash
python create_admin.py your-email@example.com
```

No default admin account or publicly known password is created.

## Optional FastAPI auth service

```bash
uvicorn auth_api:app --host 0.0.0.0 --port 8000
```

Set `COOKIE_SECURE=true` behind HTTPS. Set `AETHER_DB_PATH` if the API and Streamlit app need to share a database at a custom path. The FastAPI cookie session is a separate authentication path; the Streamlit interface currently uses its own server-side Streamlit session state and local bcrypt login.

## Database and backups

- Default database: `data/streaming.db`
- Pre-migration backups: `data/backups/`
- Override path with `AETHER_DB_PATH`
- Back up the database and test restore procedures before deploying or migrating production data.

## Playback and media rights

This project is a catalogue and discovery interface, not a source of pirated media. Playback URLs must be provided only for content you own or are licensed to distribute. The app does not bundle copyrighted films, episodes or stream links.

## Deployment notes

SQLite is suitable for local/small deployments on persistent storage. Do not deploy on ephemeral storage if user accounts and watchlists must survive restarts. For a multi-instance production deployment, use a managed relational database and shared session storage. Serve the FastAPI service and Streamlit app over HTTPS, use strong secrets, and restrict administrator access.
