from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class Politician(db.Model):
    __tablename__ = 'politicians'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    office = db.Column(db.String(128), nullable=False)
    party = db.Column(db.String(64), nullable=True)
    state = db.Column(db.String(64), nullable=False)
    year_of_election = db.Column(db.Integer, nullable=True)
    constituency = db.Column(db.String(128), nullable=True)
    photo = db.Column(db.String(256), nullable=True)  # URL or file path to image

    def __repr__(self):
        return f'<Politician {self.name} - {self.office}>'
