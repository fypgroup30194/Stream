from __future__ import annotations

import html
import logging
from pathlib import Path
from urllib.parse import quote_plus

import bcrypt
import streamlit as st

from database import get_conn, init_and_migrate
from media_guard import resolve_image
from seed_catalogue import seed

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("aetherstream.app")

st.set_page_config(page_title="AetherStream | Discover Stories", page_icon="🎬", layout="wide", initial_sidebar_state="collapsed")

# Startup is idempotent. Existing users and password hashes are never overwritten.
init_and_migrate()
seed()

css_path = Path(__file__).parent / "assets" / "theme.css"
if css_path.exists():
    st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def esc(value) -> str:
    return html.escape(str(value or ""), quote=True)


def image_path(url: str | None, kind: str = "poster") -> str:
    return resolve_image(url, kind)


def safe_external_url(url: str | None) -> str | None:
    value = (url or "").strip()
    return value if value.startswith("https://") else None


def get_titles():
    with get_conn() as conn:
        return conn.execute("SELECT * FROM titles ORDER BY is_featured DESC, is_trending DESC, release_year DESC, title COLLATE NOCASE").fetchall()


def get_profile_ids(user_id: int):
    with get_conn() as conn:
        return conn.execute("SELECT * FROM profiles WHERE user_id=? ORDER BY id", (user_id,)).fetchall()


def add_to_watchlist(profile_id: int, title_id: int):
    with get_conn() as conn:
        conn.execute("INSERT OR IGNORE INTO watchlist(profile_id,title_id) VALUES (?,?)", (profile_id, title_id))
        conn.commit()


def remove_from_watchlist(profile_id: int, title_id: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM watchlist WHERE profile_id=? AND title_id=?", (profile_id, title_id))
        conn.commit()


def is_in_watchlist(profile_id: int, title_id: int) -> bool:
    with get_conn() as conn:
        return conn.execute("SELECT 1 FROM watchlist WHERE profile_id=? AND title_id=?", (profile_id, title_id)).fetchone() is not None


def render_title_grid(rows, key_prefix: str, profile_id: int | None = None, columns: int = 6):
    if not rows:
        st.info("No titles found in this section yet.")
        return
    for start in range(0, len(rows), columns):
        chunk = rows[start:start + columns]
        cols = st.columns(columns)
        for col, title in zip(cols, chunk):
            with col:
                poster = image_path(title["poster_url"], "poster")
                st.image(poster, use_container_width=True)
                st.markdown(f"<div class='poster-title'>{esc(title['title'])}</div>", unsafe_allow_html=True)
                st.caption(f"{title['release_year'] or '—'} · {esc(title['rating'])} · {esc(title['content_type'].title())}")
                if st.button("View details", key=f"{key_prefix}_detail_{title['id']}", use_container_width=True):
                    st.session_state.selected_title_id = title["id"]
                    st.session_state.page = "Details"
                    st.rerun()
                if profile_id:
                    saved = is_in_watchlist(profile_id, title["id"])
                    label = "Remove from list" if saved else "+ My List"
                    if st.button(label, key=f"{key_prefix}_wl_{title['id']}", use_container_width=True):
                        (remove_from_watchlist if saved else add_to_watchlist)(profile_id, title["id"])
                        st.rerun()


def authenticate(email: str, password: str):
    with get_conn() as conn:
        user = conn.execute("SELECT id,email,password_hash,role FROM users WHERE email=?", (email.strip().lower(),)).fetchone()
        if user:
            try:
                valid = bcrypt.checkpw(password.encode("utf-8"), user["password_hash"].encode("utf-8"))
            except (ValueError, TypeError):
                valid = False
            if valid:
                profiles = conn.execute("SELECT * FROM profiles WHERE user_id=? ORDER BY id", (user["id"],)).fetchall()
                return dict(user), [dict(p) for p in profiles]
    return None, []


if "user" not in st.session_state:
    st.session_state.user = None
if "profiles" not in st.session_state:
    st.session_state.profiles = []
if "profile" not in st.session_state:
    st.session_state.profile = None
if "selected_title_id" not in st.session_state:
    st.session_state.selected_title_id = None
if "page" not in st.session_state:
    st.session_state.page = "Home"

all_titles = get_titles()
profile = st.session_state.profile
profile_id = profile["id"] if profile else None

# Header and navigation
h1, h2, h3 = st.columns([2.2, 6, 2])
with h1:
    st.markdown("<div class='brand-mark'>AETHER<span>STREAM</span></div>", unsafe_allow_html=True)
with h2:
    page_options = ["Home", "Explore", "Movies", "Series", "My List", "Recently Watched", "Details", "Account"]
    if st.session_state.user and st.session_state.user.get("role") == "admin":
        page_options.append("Admin Studio")
    current_index = page_options.index(st.session_state.page) if st.session_state.page in page_options else 0
    chosen = st.radio("Main navigation", page_options, index=current_index, horizontal=True, label_visibility="collapsed")
    st.session_state.page = chosen
with h3:
    if st.session_state.user:
        st.markdown(f"<div class='user-pill'>● {esc(profile['name'] if profile else 'Choose profile')}</div>", unsafe_allow_html=True)
    else:
        st.markdown("<div class='user-pill'>Guest mode</div>", unsafe_allow_html=True)

st.markdown("<div class='top-rule'></div>", unsafe_allow_html=True)

if st.session_state.page in ("My List", "Recently Watched") and not profile_id:
    st.warning("Sign in and select a viewer profile to use this feature.")
    st.session_state.page = "Account"

page = st.session_state.page

if page == "Home":
    featured = next((t for t in all_titles if t["is_featured"]), all_titles[0] if all_titles else None)
    if featured:
        backdrop = image_path(featured["backdrop_url"], "backdrop")
        st.markdown(
            f"<section class='hero'><div class='hero-copy'><div class='eyebrow'>AETHERSTREAM FEATURED</div>"
            f"<h1>{esc(featured['title'])}</h1><p>{esc(featured['synopsis'])}</p>"
            f"<div class='hero-meta'>{esc(featured['release_year'])} &nbsp; • &nbsp; {esc(featured['rating'])} &nbsp; • &nbsp; {esc(featured['genres'])}</div></div>"
            f"<div class='hero-art' style=\"background-image:linear-gradient(90deg,#090719 0%,rgba(9,7,25,.35) 100%),url('{esc(backdrop)}')\"></div></section>",
            unsafe_allow_html=True,
        )
        if st.button("Explore featured title", type="primary"):
            st.session_state.selected_title_id = featured["id"]
            st.session_state.page = "Details"
            st.rerun()
    st.markdown("### Continue exploring")
    render_title_grid([t for t in all_titles if t["is_trending"]][:12] or all_titles[:12], "home_trending", profile_id)
    st.markdown("### AetherStream Originals")
    render_title_grid([t for t in all_titles if t["is_original"]][:12], "home_originals", profile_id)
    st.markdown("### Movies")
    render_title_grid([t for t in all_titles if t["content_type"] == "movie"][:12], "home_movies", profile_id)
    st.markdown("### Series")
    render_title_grid([t for t in all_titles if t["content_type"] == "series"][:12], "home_series", profile_id)

elif page in ("Explore", "Movies", "Series"):
    st.markdown("## Find your next story")
    c1, c2, c3 = st.columns([3, 1, 1])
    with c1:
        query = st.text_input("Search by title, cast, director or genre", placeholder="Try: sci-fi, Christopher Nolan…")
    with c2:
        genre_options = ["All genres"] + sorted({g.strip() for t in all_titles for g in (t["genres"] or "").split(",") if g.strip()})
        genre = st.selectbox("Genre", genre_options)
    with c3:
        sort = st.selectbox("Sort", ["Recommended", "Newest", "Oldest", "A–Z"])
    filtered = list(all_titles)
    if page == "Movies":
        filtered = [t for t in filtered if t["content_type"] == "movie"]
    elif page == "Series":
        filtered = [t for t in filtered if t["content_type"] == "series"]
    if query:
        q = query.casefold()
        filtered = [t for t in filtered if q in (t["title"] or "").casefold() or q in (t["genres"] or "").casefold() or q in (t["cast_members"] or "").casefold() or q in (t["director"] or "").casefold()]
    if genre != "All genres":
        filtered = [t for t in filtered if genre.casefold() in (t["genres"] or "").casefold()]
    if sort == "Newest":
        filtered.sort(key=lambda t: t["release_year"] or 0, reverse=True)
    elif sort == "Oldest":
        filtered.sort(key=lambda t: t["release_year"] or 9999)
    elif sort == "A–Z":
        filtered.sort(key=lambda t: t["title"].casefold())
    st.caption(f"{len(filtered)} titles")
    render_title_grid(filtered, f"browse_{page.lower()}", profile_id)

elif page == "My List":
    with get_conn() as conn:
        saved = conn.execute("SELECT t.* FROM watchlist w JOIN titles t ON t.id=w.title_id WHERE w.profile_id=? ORDER BY w.added_at DESC", (profile_id,)).fetchall()
    st.markdown("## My List")
    render_title_grid(saved, "mylist", profile_id)

elif page == "Recently Watched":
    with get_conn() as conn:
        watched = conn.execute("SELECT t.*, h.progress_pct, h.completed, h.watched_at FROM viewing_history h JOIN titles t ON t.id=h.title_id WHERE h.profile_id=? ORDER BY h.watched_at DESC LIMIT 30", (profile_id,)).fetchall()
    st.markdown("## Recently Watched")
    if watched:
        for item in watched:
            c1, c2 = st.columns([1, 5])
            with c1:
                st.image(image_path(item["poster_url"]), use_container_width=True)
            with c2:
                st.markdown(f"**{esc(item['title'])}**")
                st.progress(min(1.0, max(0.0, float(item["progress_pct"] or 0) / 100)))
                st.caption("Completed" if item["completed"] else f"{item['progress_pct']:.0f}% watched")
    else:
        st.info("Your viewing activity will appear here when playback progress is recorded.")

elif page == "Details":
    title = next((t for t in all_titles if t["id"] == st.session_state.selected_title_id), None)
    if not title:
        st.warning("Select a title from Home or Explore first.")
    else:
        st.button("← Back", on_click=lambda: st.session_state.update(page="Home"))
        left, right = st.columns([1, 2.3], gap="large")
        with left:
            st.image(image_path(title["poster_url"]), use_container_width=True)
        with right:
            st.markdown(f"<div class='eyebrow'>{esc(title['content_type'].upper())} · {esc(title['release_year'])}</div><h1>{esc(title['title'])}</h1>", unsafe_allow_html=True)
            st.markdown(f"**{esc(title['genres'])}** &nbsp; · &nbsp; {esc(title['rating'])} &nbsp; · &nbsp; {esc(title['runtime_min'])} min")
            st.write(title["synopsis"])
            st.caption(f"Cast: {title['cast_members'] or 'Not listed'}")
            st.caption(f"Director: {title['director'] or 'Not listed'}")
            if profile_id:
                saved = is_in_watchlist(profile_id, title["id"])
                if st.button("Remove from My List" if saved else "＋ Add to My List", type="primary"):
                    (remove_from_watchlist if saved else add_to_watchlist)(profile_id, title["id"])
                    st.rerun()
            else:
                st.info("Sign in to save titles to My List.")
            trailer = safe_external_url(title["trailer_url"]) or f"https://www.youtube.com/results?search_query={quote_plus(title['title'] + ' official trailer')}"
            st.link_button("Find official trailer", trailer)
            stream_url = safe_external_url(title["stream_url"])
            if stream_url:
                st.warning("Playback links should only be configured for content you own or are licensed to distribute.")
                st.link_button("Open licensed playback", stream_url)
            else:
                st.info("Streaming playback is not configured for this title. Add an authorized stream URL in Admin Studio.")
        if title["content_type"] == "series":
            with get_conn() as conn:
                seasons = conn.execute("SELECT * FROM seasons WHERE title_id=? ORDER BY season_number", (title["id"],)).fetchall()
            if seasons:
                st.markdown("### Episodes")
                for season in seasons:
                    st.markdown(f"**{esc(season['name'])}**")
                    with get_conn() as conn:
                        eps = conn.execute("SELECT * FROM episodes WHERE season_id=? ORDER BY episode_number", (season["id"],)).fetchall()
                    for ep in eps:
                        st.caption(f"S{season['season_number']} · E{ep['episode_number']} — {ep['title']} ({ep['runtime_min']} min)")

elif page == "Account":
    st.markdown("## Your AetherStream account")
    if st.session_state.user:
        user = st.session_state.user
        st.success(f"Signed in as {user['email']} · {user['role']}")
        profiles = get_profile_ids(user["id"])
        if profiles:
            names = [f"{p['name']}" + (" · Kids" if p["is_kids"] else "") for p in profiles]
            selected = st.selectbox("Active profile", names, index=next((i for i,p in enumerate(profiles) if profile and p["id"] == profile["id"]), 0))
            selected_profile = dict(profiles[names.index(selected)])
            if not profile or profile["id"] != selected_profile["id"]:
                st.session_state.profile = selected_profile
                st.rerun()
        with st.form("new_profile"):
            new_name = st.text_input("Create another profile")
            kids = st.checkbox("Kids profile")
            if st.form_submit_button("Add profile") and new_name.strip():
                with get_conn() as conn:
                    conn.execute("INSERT INTO profiles(user_id,name,is_kids) VALUES (?,?,?)", (user["id"], new_name.strip(), int(kids)))
                    conn.commit()
                st.rerun()
        if st.button("Sign out"):
            st.session_state.user = None
            st.session_state.profiles = []
            st.session_state.profile = None
            st.session_state.page = "Home"
            st.rerun()
    else:
        login_tab, signup_tab = st.tabs(["Sign in", "Create account"])
        with login_tab:
            with st.form("login_form"):
                email = st.text_input("Email address")
                password = st.text_input("Password", type="password")
                submitted = st.form_submit_button("Sign in", type="primary", use_container_width=True)
            if submitted:
                user, profiles = authenticate(email, password)
                if user:
                    st.session_state.user = user
                    st.session_state.profiles = profiles
                    st.session_state.profile = profiles[0] if profiles else None
                    st.rerun()
                else:
                    st.error("Email or password is incorrect.")
        with signup_tab:
            with st.form("signup_form"):
                new_email = st.text_input("Email address", key="signup_email")
                new_password = st.text_input("Password (at least 8 characters)", type="password", key="signup_password")
                submitted = st.form_submit_button("Create account", type="primary", use_container_width=True)
            if submitted:
                if len(new_password) < 8:
                    st.error("Use a password with at least 8 characters.")
                else:
                    pw_hash = bcrypt.hashpw(new_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
                    try:
                        with get_conn() as conn:
                            cur = conn.execute("INSERT INTO users(email,password_hash,role) VALUES(?,?,'user')", (new_email.strip().lower(), pw_hash))
                            conn.execute("INSERT INTO profiles(user_id,name) VALUES(?,'Primary Viewer')", (cur.lastrowid,))
                            conn.execute("INSERT INTO preferences(user_id) VALUES(?)", (cur.lastrowid,))
                            conn.commit()
                        st.success("Account created. Sign in using your new credentials.")
                    except Exception as exc:
                        logger.info("Signup rejected: %s", exc)
                        st.error("That email may already be registered. Check it and try again.")

elif page == "Admin Studio":
    if not st.session_state.user or st.session_state.user.get("role") != "admin":
        st.error("Administrator access is required.")
    else:
        st.markdown("## Admin Studio")
        with get_conn() as conn:
            stats = conn.execute("SELECT COUNT(*) total, SUM(content_type='movie') movies, SUM(content_type='series') series FROM titles").fetchone()
            users_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Catalogue titles", stats["total"] or 0)
        m2.metric("Movies", stats["movies"] or 0)
        m3.metric("Series", stats["series"] or 0)
        m4.metric("Accounts", users_count)
        with st.expander("Add a catalogue title", expanded=True):
            with st.form("admin_add_title"):
                title_name = st.text_input("Title *")
                c1, c2 = st.columns(2)
                with c1:
                    content_type = st.selectbox("Content type", ["movie", "series"])
                    release_year = st.number_input("Release year", min_value=1900, max_value=2100, value=2026)
                    rating = st.selectbox("Rating", ["G", "PG", "PG-13", "R", "TV-Y", "TV-PG", "TV-14", "TV-MA"])
                with c2:
                    genre = st.text_input("Genres", placeholder="Action, Drama")
                    runtime = st.number_input("Runtime (minutes)", min_value=1, max_value=600, value=110)
                    director = st.text_input("Director")
                synopsis = st.text_area("Synopsis")
                poster_url = st.text_input("Poster URL (optional)")
                backdrop_url = st.text_input("Backdrop URL (optional)")
                trailer_url = st.text_input("Official trailer URL (optional)")
                stream_url = st.text_input("Authorized playback URL (optional)")
                featured = st.checkbox("Feature on home page")
                original = st.checkbox("AetherStream Original")
                submitted = st.form_submit_button("Add title", type="primary")
            if submitted:
                if not title_name.strip():
                    st.error("Title is required.")
                else:
                    with get_conn() as conn:
                        conn.execute("""INSERT INTO titles(title,content_type,synopsis,poster_url,backdrop_url,release_year,genres,rating,director,runtime_min,trailer_url,stream_url,is_featured,is_original,poster_valid,backdrop_valid)
                            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,0,0)""", (title_name.strip(), content_type, synopsis.strip() or "No synopsis has been added yet.", poster_url.strip() or "assets/fallback_poster.svg", backdrop_url.strip() or "assets/fallback_backdrop.svg", int(release_year), genre.strip(), rating, director.strip(), int(runtime), trailer_url.strip(), stream_url.strip(), int(featured), int(original)))
                        conn.commit()
                    st.success("Title added to the catalogue.")
                    st.rerun()
        with st.expander("Manage existing titles"):
            title_map = {f"{t['title']} · #{t['id']}": t for t in all_titles}
            if title_map:
                selected_label = st.selectbox("Choose title", list(title_map))
                selected_title = title_map[selected_label]
                st.write(f"{selected_title['content_type'].title()} · {selected_title['release_year']} · {selected_title['genres']}")
                if st.button("Delete selected title", type="secondary"):
                    with get_conn() as conn:
                        conn.execute("DELETE FROM titles WHERE id=?", (selected_title["id"],))
                        conn.commit()
                    st.success("Title deleted.")
                    st.rerun()

st.markdown("<footer class='footer-note'>AETHERSTREAM · Discover stories worth staying in for. · Playback is available only for authorized content.</footer>", unsafe_allow_html=True)
