#!/usr/bin/env python3
"""Clear all vendors from database."""
import sys
sys.path.insert(0, '/home/maria/PROJ/event-plan/backend')

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from models import Vendor

# Database connection
DATABASE_URL = "sqlite:///eventflow.db"
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)

db = SessionLocal()
try:
    count = db.query(Vendor).count()
    db.query(Vendor).delete()
    db.commit()
    print(f"Deleted {count} vendors from database")
except Exception as e:
    print(f"Error: {e}")
    db.rollback()
finally:
    db.close()
