
from sqlalchemy import create_engine, URL
from sqlalchemy.orm import sessionmaker, declarative_base

# MySQL database connection details
DB_USER = "root"
DB_PASSWORD = "Nikita@1024"
DB_HOST = "localhost"
DB_PORT = 3306
DB_NAME = "dosemate_db"

# Safely create database URL
DATABASE_URL = URL.create(
    drivername="mysql+pymysql",
    username=DB_USER,
    password=DB_PASSWORD,
    host=DB_HOST,
    port=DB_PORT,
    database=DB_NAME
)

# Create database engine
engine = create_engine(
    DATABASE_URL,
    echo=True
)

# Create database session
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

# Base class for database models
Base = declarative_base()


# Database session dependency
def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
