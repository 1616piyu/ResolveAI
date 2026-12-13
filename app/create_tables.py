from app.database import Base, engine
from app.models.incident import Incident

Base.metadata.create_all(bind=engine)

print("Database tables created successfully.")