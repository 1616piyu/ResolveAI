
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import DeclarativeBase, sessionmaker


# --------------------------------------------------
# 1. Project configuration
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables from the project root .env file
load_dotenv(BASE_DIR / ".env")


# --------------------------------------------------
# 2. SQLAlchemy Base
# --------------------------------------------------

class Base(DeclarativeBase):
    """
    Base class for all SQLAlchemy database models.

    Models such as Incident will inherit from this class.
    SQLAlchemy uses Base.metadata to track database tables.
    """
    pass


# --------------------------------------------------
# 3. Database connection configuration
# --------------------------------------------------

database_url = URL.create(
    drivername="postgresql+psycopg",
    username=os.getenv("DB_USER", "postgres"),
    password=os.getenv("DB_PASSWORD"),
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", "5432")),
    database=os.getenv("DB_NAME", "resolveai"),
)


# --------------------------------------------------
# 4. SQLAlchemy Engine
# --------------------------------------------------

engine = create_engine(
    database_url,
    pool_pre_ping=True,
    connect_args={"connect_timeout": 10},
)
# Create a database session factory
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False,
)

# --------------------------------------------------
# 5. Database connection test
# --------------------------------------------------

def test_connection():
    """Test the PostgreSQL database connection."""

    with engine.connect() as connection:
        result = connection.execute(
            text("SELECT current_database()")
        )

        database_name = result.scalar_one()

        print(
            f"Connected successfully to database: {database_name}"
        )


# Run connection test when this file is executed directly
if __name__ == "__main__":
    test_connection()
