import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone
import bcrypt
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, EmailStr
from database import get_conn, init_and_migrate

app = FastAPI(title="AetherStream Auth & Cookie API")
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"
SESSION_DAYS = int(os.getenv("SESSION_DAYS", "7"))

@app.on_event("startup")
def on_startup():
    init_and_migrate()

def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

class Credentials(BaseModel):
    email: EmailStr
    password: str

class PreferencesIn(BaseModel):
    theme: str = "aurora-dark"
    language: str = "en"

@app.post("/auth/signup")
def signup(payload: Credentials):
    pw_hash = bcrypt.hashpw(payload.password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    with get_conn() as conn:
        try:
            cur = conn.execute(
                "INSERT INTO users (email, password_hash, role) VALUES (?, ?, 'user')",
                (payload.email.lower(), pw_hash),
            )
            uid = cur.lastrowid
            conn.execute("INSERT INTO profiles (user_id, name) VALUES (?, 'Primary Viewer')", (uid,))
            conn.execute("INSERT INTO preferences (user_id) VALUES (?)", (uid,))
            conn.commit()
        except Exception:
            raise HTTPException(status_code=409, detail="Email already registered")
    return {"status": "created"}

@app.post("/auth/login")
def login(payload: Credentials, response: Response):
    with get_conn() as conn:
        user = conn.execute(
            "SELECT id, email, password_hash, role FROM users WHERE email = ?",
            (payload.email.lower(),),
        ).fetchone()
        if not user or not bcrypt.checkpw(payload.password.encode("utf-8"), user["password_hash"].encode("utf-8")):
            raise HTTPException(status_code=401, detail="Invalid credentials")

        raw_token = secrets.token_urlsafe(32)
        expires = (datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)).isoformat()
        prof = conn.execute("SELECT id FROM profiles WHERE user_id = ? ORDER BY id LIMIT 1", (user["id"],)).fetchone()
        conn.execute(
            "INSERT INTO sessions (token_hash, user_id, active_profile_id, expires_at) VALUES (?, ?, ?, ?)",
            (_hash(raw_token), user["id"], prof["id"] if prof else None, expires),
        )
        prefs = conn.execute("SELECT theme, language FROM preferences WHERE user_id = ?", (user["id"],)).fetchone()
        conn.commit()

    opts = dict(httponly=True, secure=COOKIE_SECURE, samesite="lax", path="/")
    response.set_cookie("aether_session", raw_token, max_age=SESSION_DAYS * 86400, **opts)
    if prefs:
        response.set_cookie("aether_theme", prefs["theme"], max_age=30 * 86400, **opts)
        response.set_cookie("aether_lang", prefs["language"], max_age=30 * 86400, **opts)
    return {"email": user["email"], "role": user["role"]}

def current_session(request: Request):
    raw = request.cookies.get("aether_session")
    if not raw:
        raise HTTPException(status_code=401, detail="No active session cookie")
    now = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        row = conn.execute(
            """SELECT s.user_id, s.active_profile_id, u.email, u.role
               FROM sessions s JOIN users u ON u.id = s.user_id
               WHERE s.token_hash = ? AND s.expires_at > ?""",
            (_hash(raw), now),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=401, detail="Session expired or invalid")
    return dict(row)

@app.get("/auth/session")
def get_session(sess=Depends(current_session)):
    return sess

@app.post("/auth/logout")
def logout(request: Request, response: Response):
    raw = request.cookies.get("aether_session")
    if raw:
        with get_conn() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash(raw),))
            conn.commit()
    response.delete_cookie("aether_session", path="/")
    return {"status": "destroyed"}

@app.put("/preferences")
def update_preferences(payload: PreferencesIn, response: Response, sess=Depends(current_session)):
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO preferences (user_id, theme, language) VALUES (?, ?, ?)
               ON CONFLICT(user_id) DO UPDATE SET theme=excluded.theme, language=excluded.language""",
            (sess["user_id"], payload.theme, payload.language),
        )
        conn.commit()
    opts = dict(httponly=True, secure=COOKIE_SECURE, samesite="lax", path="/")
    response.set_cookie("aether_theme", payload.theme, max_age=30 * 86400, **opts)
    response.set_cookie("aether_lang", payload.language, max_age=30 * 86400, **opts)
    return {"status": "saved"}
