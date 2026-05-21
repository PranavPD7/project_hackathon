"""Clear all meeting data from the database for fresh re-ingest."""
from backend.database import SessionLocal
from sqlalchemy import text, inspect

db = SessionLocal()
engine = db.get_bind()
inspector = inspect(engine)
tables = [t for t in inspector.get_table_names()]
print("Tables found:", tables)

# Order matters for foreign keys - delete children first
for table in tables:
    try:
        db.execute(text(f"DELETE FROM {table}"))
        print(f"  Cleared: {table}")
    except Exception as e:
        db.rollback()
        print(f"  Skip {table}: {e}")

db.commit()
db.close()
print("Done - database cleared!")
