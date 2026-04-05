import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'placeholder-secret-key-for-dev'
    # Placeholder for future MySQL connection
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'sqlite:///cleankerala.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
