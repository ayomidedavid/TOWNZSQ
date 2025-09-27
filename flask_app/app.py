import pymysql
pymysql.install_as_MySQLdb()
from flask import Flask, render_template, request, session, flash, redirect, url_for
from flask_app.auth import auth_bp, google_bp  # removed apple_bp
from flask_app.models import db, User, Politician
from flask_app.config import Config

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)
app.register_blueprint(auth_bp)
app.register_blueprint(google_bp, url_prefix="/login")  # removed app.register_blueprint(apple_bp, url_prefix="/login")

# News page for state-based news
from flask_app.models import News  # ensure News is imported after db is initialized
@app.route('/news')
def news():
    user_id = session.get('user_id')
    user = None
    news_items = []
    if user_id:
        user = User.query.get(user_id)
        if user and user.state:
            news_items = News.query.filter(db.func.lower(News.state) == user.state.strip().lower()).order_by(News.published_at.desc()).all()
    return render_template('news.html', user=user, news_items=news_items)


import os
import pandas as pd
# Load leaders data from CSV
CSV_PATH = os.path.join(os.path.dirname(__file__), 'final data template.csv')
df_leaders = pd.read_csv(CSV_PATH)

@app.route('/state-dashboard', methods=['GET'])
def state_dashboard():
    user_id = session.get('user_id')
    state = None
    leaders = None
    user = None
    if user_id:
        user = User.query.get(user_id)
        if user and user.state:
            state = user.state.strip().lower()
            politicians = Politician.query.filter(db.func.lower(Politician.state) == state).all()
            if politicians:
                leaders = [
                    {
                        'role': p.office,
                        'name': p.name,
                        'party': p.party,
                        'year': p.year_of_election,
                        'constituency': p.constituency,
                        'photo': p.photo
                    }
                    for p in politicians
                ]
    return render_template('state_dashboard.html', state=state, leaders=leaders, user=user)

@app.route('/')
def home():
    return render_template('auth.html')

from flask_app.models import CommunityPost

@app.route('/community', methods=['GET', 'POST'])
def community():
    user_id = session.get('user_id')
    user = None
    posts = []
    search_query = request.args.get('search', '').strip()
    if user_id:
        user = User.query.get(user_id)
        if user and user.state:
            # Handle new post submission
            if request.method == 'POST' and not search_query:
                title = request.form.get('title')
                content = request.form.get('content')
                image_url = video_url = audio_url = None
                image = request.files.get('image')
                audio = request.files.get('audio')
                video = request.files.get('video')
                if image and image.filename:
                    filename = secure_filename(image.filename)
                    image_url = upload_to_s3(image, f'community_images/{filename}', image.content_type)
                    if image_url is None:
                        flash('Image upload failed. Please contact admin or check S3 config.', 'danger')
                if audio and audio.filename:
                    filename = secure_filename(audio.filename)
                    audio_url = upload_to_s3(audio, f'community_audio/{filename}', audio.content_type)
                    if audio_url is None:
                        flash('Audio upload failed. Please contact admin or check S3 config.', 'danger')
                if video and video.filename:
                    filename = secure_filename(video.filename)
                    video_url = upload_to_s3(video, f'community_videos/{filename}', video.content_type)
                    if video_url is None:
                        flash('Video upload failed. Please contact admin or check S3 config.', 'danger')
                if title and content:
                    # Prevent duplicate posts by the same user with same title and content
                    if CommunityPost.query.filter_by(user_id=user.id, title=title, content=content).first():
                        flash('Duplicate post detected. You have already posted this update.', 'warning')
                    else:
                        post = CommunityPost(
                            user_id=user.id,
                            state=user.state.strip(),
                            title=title,
                            content=content,
                            image_url=image_url,
                            video_url=video_url,
                            audio_url=audio_url
                        )
                        db.session.add(post)
                        db.session.commit()
            # Show posts for user's state, filtered by search if provided
            query = CommunityPost.query.filter(db.func.lower(CommunityPost.state) == user.state.strip().lower())
            if search_query:
                query = query.filter(
                    (CommunityPost.title.ilike(f'%{search_query}%')) |
                    (CommunityPost.content.ilike(f'%{search_query}%'))
                )
            posts = query.order_by(CommunityPost.created_at.desc()).all()
            # Attach like count and comments to each post
            for post in posts:
                from flask_app.models import CommunityLike, CommunityComment
                post.likes_count = CommunityLike.query.filter_by(post_id=post.id).count()
                post.comments = CommunityComment.query.filter_by(post_id=post.id).order_by(CommunityComment.created_at.asc()).all()
    return render_template('community.html', user=user, posts=posts)


@app.route('/community/like', methods=['POST'])
def like_post():
    user_id = session.get('user_id')
    post_id = request.form.get('post_id')
    if user_id and post_id:
        # Prevent duplicate likes
        from flask_app.models import CommunityLike
        if not CommunityLike.query.filter_by(user_id=user_id, post_id=post_id).first():
            like = CommunityLike(user_id=user_id, post_id=post_id)
            db.session.add(like)
            db.session.commit()
    return redirect(url_for('community'))

@app.route('/community/comment', methods=['POST'])
def comment_post():
    user_id = session.get('user_id')
    post_id = request.form.get('post_id')
    content = request.form.get('content')
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    if not user_id:
        msg = 'You must be logged in to comment.'
        if is_ajax:
            return {'success': False, 'message': msg}, 401
        flash(msg, 'danger')
        return redirect(url_for('community'))
    elif not post_id or not content:
        msg = 'Comment cannot be empty.'
        if is_ajax:
            return {'success': False, 'message': msg}, 400
        flash(msg, 'warning')
        return redirect(url_for('community'))
    else:
        from flask_app.models import CommunityComment
        comment = CommunityComment(user_id=user_id, post_id=post_id, content=content)
        db.session.add(comment)
        db.session.commit()
        msg = 'Comment posted!'
        if is_ajax:
            return {
                'success': True,
                'message': msg,
                'comment': {
                    'user_id': user_id,
                    'content': content,
                    'created_at': comment.created_at.strftime('%Y-%m-%d %H:%M') if comment.created_at else ''
                }
            }, 200
        flash(msg, 'success')
        return redirect(url_for('community'))


import boto3
from werkzeug.utils import secure_filename

# AWS S3 config (set these in your .env or config)
S3_BUCKET = os.getenv('S3_BUCKET')
S3_REGION = os.getenv('S3_REGION')
S3_ACCESS_KEY = os.getenv('S3_ACCESS_KEY')
S3_SECRET_KEY = os.getenv('S3_SECRET_KEY')

def upload_to_s3(file, filename, content_type):
    if not S3_BUCKET:
        print('ERROR: S3_BUCKET is not set. Check your environment variables or config.')
        return None
    s3 = boto3.client(
        's3',
        region_name=S3_REGION,
        aws_access_key_id=S3_ACCESS_KEY,
        aws_secret_access_key=S3_SECRET_KEY
    )
    try:
        s3.upload_fileobj(
            file,
            S3_BUCKET,
            filename,
            ExtraArgs={'ContentType': content_type, 'ACL': 'public-read'}
        )
        return f'https://{S3_BUCKET}.s3.{S3_REGION}.amazonaws.com/{filename}'
    except Exception as e:
        print(f'Error uploading to S3: {e}')
        return None

# TODO: Configure OAuth for Google/Apple, implement PVC verification, and secure user profile creation.
@app.route('/profile', methods=['GET', 'POST'])
def profile():
    user_id = session.get('user_id')
    if not user_id:
        flash('You must be logged in to view your profile.', 'danger')
        return redirect(url_for('auth.login'))
    user = User.query.get(user_id)
    if request.method == 'POST':
        username = request.form.get('username')
        full_name = request.form.get('full_name')
        age = request.form.get('age')
        state = request.form.get('state')
        pvc_number = request.form.get('pvc_number')
        # Prevent duplicate usernames
        if username and username != user.username and User.query.filter_by(username=username).first():
            flash('Username already taken.', 'warning')
        else:
            user.username = username
            user.full_name = full_name
            user.age = age
            user.state = state
            user.pvc_number = pvc_number
            db.session.commit()
            flash('Profile updated successfully!', 'success')
    return render_template('profile.html', user=user)

if __name__ == '__main__':
    app.run(debug=True)
