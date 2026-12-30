"""Promote an existing account to admin without creating a default password."""
import argparse
from database import get_conn, init_and_migrate

parser = argparse.ArgumentParser(description="Promote an existing AetherStream account to administrator")
parser.add_argument("email", help="Email address of the existing account")
args = parser.parse_args()
init_and_migrate()
with get_conn() as conn:
    cur = conn.execute("UPDATE users SET role='admin' WHERE email=?", (args.email.strip().lower(),))
    conn.commit()
    if cur.rowcount:
        print("Administrator role granted.")
    else:
        print("No account found. Create an account in the app first, then run this command.")
