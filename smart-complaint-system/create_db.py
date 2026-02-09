"""Create the database tables without importing the main app (avoids loading heavy ML model).

Run with: python create_db.py
"""
from flask import Flask
from config import Config
from extensions import db


def main():
    app = Flask(__name__)
    app.config.from_object(Config)
    db.init_app(app)

    with app.app_context():
        # import models so SQLAlchemy knows about tables
        import models  # noqa: F401
        db.create_all()
        print("Database tables created using:", app.config['SQLALCHEMY_DATABASE_URI'])


if __name__ == '__main__':
    main()
