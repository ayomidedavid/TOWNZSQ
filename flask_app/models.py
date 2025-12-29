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
    photo = db.Column(db.String(256), nullable=True)
    dark_mode = db.Column(db.Boolean, nullable=False, server_default='0', default=False)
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

class CommunityPost(db.Model):
    __tablename__ = 'community_posts'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    state = db.Column(db.String(64), nullable=False)
    content = db.Column(db.Text, nullable=False)
    image_url = db.Column(db.String(512), nullable=True)
    video_url = db.Column(db.String(512), nullable=True)
    audio_url = db.Column(db.String(512), nullable=True)
    created_at = db.Column(db.DateTime, server_default=db.func.current_timestamp())
    # Relationship to user
    user = db.relationship('User', backref='community_posts')
    # No title column: uniqueness by user and content can be enforced if desired

    def __repr__(self):
        return f'<CommunityPost {self.id} by {self.user_id}>'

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


class Upload(db.Model):
    """Stores metadata about uploaded files (avatars, post media etc.).
    This replaces previous JSON metadata files and allows queries from the DB.
    """
    __tablename__ = 'uploads'
    id = db.Column(db.Integer, primary_key=True)
    stored_name = db.Column(db.String(256), nullable=False)
    original_name = db.Column(db.String(256), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    upload_type = db.Column(db.String(64), nullable=True)  # e.g. 'avatar','community_image'
    url = db.Column(db.String(1024), nullable=False)
    created_at = db.Column(db.DateTime, server_default=db.func.current_timestamp())

    user = db.relationship('User', backref='uploads')

    def __repr__(self):
        return f'<Upload {self.stored_name} ({self.upload_type})>'
