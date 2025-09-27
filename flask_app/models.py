from flask_sqlalchemy import SQLAlchemy
db = SQLAlchemy()

# News model for state-based news
class News(db.Model):
    __tablename__ = 'news'
    __table_args__ = {'extend_existing': True}
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(256), nullable=False)
    content = db.Column(db.Text, nullable=False)
    state = db.Column(db.String(64), nullable=False)
    url = db.Column(db.String(512), nullable=True)
    published_at = db.Column(db.DateTime, server_default=db.func.current_timestamp())

    def __repr__(self):
        return f'<News {self.title} - {self.state}>'

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(128), unique=True, nullable=False)
    password_hash = db.Column(db.String(256))
    age = db.Column(db.Integer)
    state = db.Column(db.String(64))
    pvc_number = db.Column(db.String(64))
    is_verified = db.Column(db.Boolean, default=False)
    provider = db.Column(db.String(32))
    provider_id = db.Column(db.String(128))
    full_name = db.Column(db.String(128))
    username = db.Column(db.String(64), unique=True, nullable=False)
    created_at = db.Column(db.DateTime, server_default=db.func.current_timestamp())

    def __repr__(self):
        return f'<User {self.email}>'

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


    def __repr__(self):
        return f'<News {self.title} - {self.state}>'

class CommunityPost(db.Model):
    __tablename__ = 'community_posts'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    state = db.Column(db.String(64), nullable=False)
    title = db.Column(db.String(256), nullable=False)
    content = db.Column(db.Text, nullable=False)
    image_url = db.Column(db.String(512), nullable=True)
    video_url = db.Column(db.String(512), nullable=True)
    audio_url = db.Column(db.String(512), nullable=True)
    created_at = db.Column(db.DateTime, server_default=db.func.current_timestamp())
    # Relationship to user
    user = db.relationship('User', backref='community_posts')
    __table_args__ = (db.UniqueConstraint('user_id', 'title', 'content', name='unique_user_post'),)

    def __repr__(self):
        return f'<CommunityPost {self.title} by {self.user_id}>'

class CommunityLike(db.Model):
    __tablename__ = 'community_likes'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    post_id = db.Column(db.Integer, db.ForeignKey('community_posts.id'), nullable=False)
    created_at = db.Column(db.DateTime, server_default=db.func.current_timestamp())

class CommunityComment(db.Model):
    __tablename__ = 'community_comments'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    post_id = db.Column(db.Integer, db.ForeignKey('community_posts.id'), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, server_default=db.func.current_timestamp())
    user = db.relationship('User', backref='community_comments')
