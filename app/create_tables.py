from app.database import Base, engine
from app.models import Incident, RunbookChunk  # Register all database models

Base.metadata.create_all(bind=engine)

print("Database tables created successfully.")