from database import init_and_migrate

if __name__ == "__main__":
    init_and_migrate()
    print("Migration 001 completed with automatic backup.")
