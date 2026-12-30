"""Seed a small, real-title demo catalogue without fake streams or credentials.

Existing catalogues are never replaced or topped up with generated placeholder titles.
All seeded artwork uses local fallbacks so broken third-party image URLs are avoided.
"""
from database import get_conn, init_and_migrate

CATALOGUE = [
    ("The Dark Knight", "movie", 2008, "Action, Crime, Drama", "PG-13", 152, "Batman faces a criminal mastermind who pushes Gotham into chaos.", "Christopher Nolan", 1, 1),
    ("Inception", "movie", 2010, "Science Fiction, Action, Thriller", "PG-13", 148, "A skilled thief enters dreams to steal secrets and attempt an impossible idea.", "Christopher Nolan", 1, 0),
    ("Interstellar", "movie", 2014, "Science Fiction, Drama, Adventure", "PG-13", 169, "A team travels beyond Earth in search of a future for humanity.", "Christopher Nolan", 1, 0),
    ("Dune", "movie", 2021, "Science Fiction, Adventure", "PG-13", 155, "A gifted heir travels to a dangerous desert world central to the future of his family.", "Denis Villeneuve", 1, 1),
    ("Dune: Part Two", "movie", 2024, "Science Fiction, Adventure", "PG-13", 166, "Paul Atreides joins the Fremen while confronting the future he has foreseen.", "Denis Villeneuve", 1, 0),
    ("The Matrix", "movie", 1999, "Science Fiction, Action", "R", 136, "A hacker discovers that reality is not what it seems.", "The Wachowskis", 0, 0),
    ("Mad Max: Fury Road", "movie", 2015, "Action, Adventure, Science Fiction", "R", 120, "A high-octane escape across a desolate wasteland becomes a fight for freedom.", "George Miller", 0, 0),
    ("Blade Runner 2049", "movie", 2017, "Science Fiction, Mystery, Drama", "R", 164, "A blade runner uncovers a secret that could reshape society.", "Denis Villeneuve", 0, 0),
    ("Arrival", "movie", 2016, "Science Fiction, Drama, Mystery", "PG-13", 116, "A linguist is recruited to communicate with visitors from beyond Earth.", "Denis Villeneuve", 0, 0),
    ("The Batman", "movie", 2022, "Action, Crime, Mystery", "PG-13", 176, "A young Batman investigates corruption and a series of cryptic crimes.", "Matt Reeves", 0, 0),
    ("Joker", "movie", 2019, "Crime, Drama, Thriller", "R", 122, "A struggling comedian descends into a life-changing spiral in Gotham.", "Todd Phillips", 0, 0),
    ("Oppenheimer", "movie", 2023, "Drama, History, Thriller", "R", 180, "The story of the scientist whose work helped usher in the atomic age.", "Christopher Nolan", 0, 0),
    ("The Shawshank Redemption", "movie", 1994, "Drama", "R", 142, "Two prisoners build an unlikely friendship over decades in prison.", "Frank Darabont", 0, 0),
    ("The Lord of the Rings: The Fellowship of the Ring", "movie", 2001, "Fantasy, Adventure", "PG-13", 178, "A fellowship sets out to destroy an ancient source of immense power.", "Peter Jackson", 0, 0),
    ("Spider-Man: Into the Spider-Verse", "movie", 2018, "Animation, Action, Adventure", "PG", 117, "A teenager discovers a new kind of heroism across parallel worlds.", "Bob Persichetti, Peter Ramsey, Rodney Rothman", 0, 0),
    ("Top Gun: Maverick", "movie", 2022, "Action, Drama", "PG-13", 130, "A veteran pilot trains an elite group for a demanding mission.", "Joseph Kosinski", 0, 0),
    ("Gladiator", "movie", 2000, "Action, Drama, Adventure", "R", 155, "A betrayed Roman general seeks justice in the arena.", "Ridley Scott", 0, 0),
    ("Parasite", "movie", 2019, "Thriller, Drama", "R", 132, "Two families become entangled in a story of class and deception.", "Bong Joon-ho", 0, 0),
    ("Everything Everywhere All at Once", "movie", 2022, "Science Fiction, Comedy, Adventure", "R", 139, "An overwhelmed laundromat owner discovers the fate of the multiverse rests with her.", "Daniel Kwan, Daniel Scheinert", 0, 0),
    ("A Quiet Place", "movie", 2018, "Horror, Thriller, Drama", "PG-13", 90, "A family must live in silence to survive a terrifying threat.", "John Krasinski", 0, 0),
    ("Game of Thrones", "series", 2011, "Fantasy, Drama, Adventure", "TV-MA", 57, "Noble families struggle for power across the kingdoms of Westeros.", "David Benioff, D. B. Weiss", 1, 1),
    ("House of the Dragon", "series", 2022, "Fantasy, Drama, Action", "TV-MA", 60, "A dynastic struggle threatens to tear House Targaryen apart.", "Ryan Condal, George R. R. Martin", 1, 0),
    ("The Last of Us", "series", 2023, "Drama, Science Fiction, Horror", "TV-MA", 55, "A hardened survivor escorts a teenager across a dangerous post-pandemic world.", "Craig Mazin, Neil Druckmann", 1, 0),
    ("Succession", "series", 2018, "Drama, Comedy", "TV-MA", 60, "The powerful Roy family battles over control of a global media empire.", "Jesse Armstrong", 0, 0),
    ("The Sopranos", "series", 1999, "Crime, Drama", "TV-MA", 55, "A New Jersey mob boss balances family life with criminal leadership.", "David Chase", 0, 0),
    ("The Wire", "series", 2002, "Crime, Drama", "TV-MA", 60, "Baltimore institutions are examined through the lives of police and residents.", "David Simon", 0, 0),
    ("Chernobyl", "series", 2019, "Drama, History, Thriller", "TV-MA", 60, "A dramatization of the disaster and the people who responded to it.", "Craig Mazin", 0, 1),
    ("True Detective", "series", 2014, "Crime, Drama, Mystery", "TV-MA", 60, "Detectives investigate disturbing cases that leave lasting marks.", "Nic Pizzolatto", 0, 0),
    ("The Penguin", "series", 2024, "Crime, Drama", "TV-MA", 55, "Oz Cobb navigates Gotham's criminal underworld in pursuit of power.", "Lauren LeFranc", 0, 0),
    ("Euphoria", "series", 2019, "Drama", "TV-MA", 55, "High school students navigate identity, relationships and difficult choices.", "Sam Levinson", 0, 0),
    ("The White Lotus", "series", 2021, "Comedy, Drama", "TV-MA", 60, "Guests and staff at luxury resorts become caught in dark social satire.", "Mike White", 0, 0),
    ("Westworld", "series", 2016, "Science Fiction, Drama, Mystery", "TV-MA", 60, "A futuristic theme park raises questions about consciousness and control.", "Jonathan Nolan, Lisa Joy", 0, 0),
    ("The Bear", "series", 2022, "Comedy, Drama", "TV-MA", 30, "A chef returns home to run his family's struggling sandwich shop.", "Christopher Storer", 0, 0),
    ("Severance", "series", 2022, "Science Fiction, Thriller, Drama", "TV-MA", 50, "Employees undergo a procedure that separates work memories from personal life.", "Dan Erickson", 0, 0),
    ("Stranger Things", "series", 2016, "Science Fiction, Horror, Drama", "TV-14", 50, "A group of friends encounters supernatural mysteries in their small town.", "The Duffer Brothers", 0, 0),
    ("Dark", "series", 2017, "Science Fiction, Mystery, Thriller", "TV-MA", 55, "A missing child exposes secrets spanning generations in a German town.", "Baran bo Odar, Jantje Friese", 0, 0),
    ("Breaking Bad", "series", 2008, "Crime, Drama, Thriller", "TV-MA", 48, "A chemistry teacher enters the drug trade after a life-changing diagnosis.", "Vince Gilligan", 0, 0),
    ("Better Call Saul", "series", 2015, "Crime, Drama", "TV-MA", 50, "A struggling lawyer transforms into the morally flexible Saul Goodman.", "Vince Gilligan, Peter Gould", 0, 0),
    ("Sherlock", "series", 2010, "Crime, Mystery, Drama", "TV-14", 90, "A brilliant consulting detective solves modern mysteries in London.", "Mark Gatiss, Steven Moffat", 0, 0),
    ("Peaky Blinders", "series", 2013, "Crime, Drama", "TV-MA", 60, "A Birmingham gang rises through the criminal underworld after World War I.", "Steven Knight", 0, 0),
]


def seed() -> int:
    init_and_migrate()
    with get_conn() as conn:
        existing = conn.execute("SELECT COUNT(*) FROM titles").fetchone()[0]
        if existing:
            return existing
        for idx, row in enumerate(CATALOGUE):
            title, content_type, year, genres, rating, runtime, synopsis, director, featured, trending = row
            cur = conn.execute(
                """INSERT INTO titles(title,content_type,synopsis,poster_url,poster_valid,backdrop_url,backdrop_valid,
                   release_year,genres,rating,director,runtime_min,is_featured,is_original,is_trending,availability)
                   VALUES(?,?,?,'assets/fallback_poster.svg',1,'assets/fallback_backdrop.svg',1,?,?,?,?,?,?,0,?,'available')""",
                (title, content_type, synopsis, year, genres, rating, director, runtime, featured, trending),
            )
            if content_type == "series":
                title_id = cur.lastrowid
                for season_no in (1, 2):
                    scur = conn.execute("INSERT INTO seasons(title_id,season_number,name) VALUES(?,?,?)", (title_id, season_no, f"Season {season_no}"))
                    season_id = scur.lastrowid
                    for ep_no in range(1, 4):
                        conn.execute("INSERT INTO episodes(season_id,episode_number,title,synopsis,runtime_min) VALUES(?,?,?,?,?)", (season_id, ep_no, f"Episode {ep_no}", f"Episode {ep_no} of Season {season_no}.", 48))
        conn.commit()
        return conn.execute("SELECT COUNT(*) FROM titles").fetchone()[0]


if __name__ == "__main__":
    print(f"Catalogue ready: {seed()} titles")
