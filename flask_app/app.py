import pymysql
pymysql.install_as_MySQLdb()
from flask import Flask, render_template, request, session, flash, redirect, url_for, get_flashed_messages
from flask_app.auth import auth_bp, google_bp  # removed apple_bp
from flask_app.models import db, User, Politician
from flask_app.config import Config

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)
app.register_blueprint(auth_bp)
app.register_blueprint(google_bp, url_prefix="/login")  # removed app.register_blueprint(apple_bp, url_prefix="/login")


@app.context_processor
def inject_user():
    """Make the current user available in all templates as `current_user` and `user`.
    Safe lookup: if DB isn't available yet, return None.
    """
    user = None
    try:
        user_id = session.get('user_id')
        if user_id:
            user = User.query.get(user_id)
    except Exception:
        # If DB isn't initialized or query fails, fail gracefully
        user = None
    return dict(current_user=user, user=user)


def display_name_for_user(user_obj):
    """Return a friendly display name for a User object.
    Preference order: full_name > username > masked email > fallback 'User <id>'.
    """
    if not user_obj:
        return ''
    try:
        full = getattr(user_obj, 'full_name', None)
        uname = getattr(user_obj, 'username', None)
        if full and uname:
            return f"{full} (@{uname})"
        if full:
            return full
        if uname:
            return uname
        email = getattr(user_obj, 'email', None) or ''
        if '@' in email:
            name, domain = email.split('@', 1)
            if len(name) <= 2:
                masked = name[0] + '***'
            else:
                masked = name[0] + '***' + name[-1]
            return f"{masked}@{domain}"
    except Exception:
        pass
    return f"User {getattr(user_obj, 'id', '')}"

# Make the helper available in templates as `display_name`
app.jinja_env.globals['display_name'] = display_name_for_user

# News page for state-based news
from flask_app.models import News  # ensure News is imported after db is initialized
from sqlalchemy import or_
from flask_app.news_fetcher import fetch_state_news


@app.route('/news')
def news():
    user_id = session.get('user_id')
    user = None
    news_items = []
    if user_id:
        user = User.query.get(user_id)
        if user and user.state:
            # First attempt: fetch from DB. Include platform-wide items (state='All' or 'National')
            user_state_l = user.state.strip().lower()
            news_items = News.query.filter(
                or_(
                    db.func.lower(News.state) == user_state_l,
                    db.func.lower(News.state) == 'all',
                    db.func.lower(News.state) == 'national'
                )
            ).order_by(News.published_at.desc()).all()
            # If DB empty and API configured, fetch live from provider as a fallback (not persisted)
            if not news_items and app.config.get('NEWS_API_KEY'):
                fetched = fetch_state_news(user.state, max_results=app.config.get('NEWS_API_MAX_RESULTS', 10))
                # Convert normalized dicts into simple objects expected by template
                class SimpleNews:
                    def __init__(self, d):
                        self.title = d.get('title')
                        self.content = d.get('content')
                        self.url = d.get('url')
                        # published_at might be str; leave as-is for template formatting
                        self.published_at = d.get('published_at')

                news_items = [SimpleNews(a) for a in fetched]
    return render_template('news.html', user=user, news_items=news_items)


import os
import json
import uuid
from datetime import datetime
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
    # If no logged-in user or no state, show national leaders from the CSV as a fallback
    if not leaders:
        try:
            # df_leaders is loaded at module import from 'final data template.csv'
            # Map CSV columns to the template fields
            leaders = []
            for _, row in df_leaders.iterrows():
                leaders.append({
                    'role': row.get('Office ') or row.get('Office') or '',
                    'name': row.get('Name') or '',
                    'party': row.get('Party') or '',
                    'year': row.get('Year of Election') or row.get('Year') or '',
                    'constituency': row.get('Constituency') or '',
                    'photo': row.get('Photo') or ''
                })
            # Use a friendly label for the template header
            if not state:
                state = 'National'
        except Exception:
            # If CSV loading fails for any reason, leave leaders as None so template can show a message
            leaders = leaders
    return render_template('state_dashboard.html', state=state, leaders=leaders, user=user)

@app.route('/')
def home():
    # Always send visitors to the auth landing page. This makes the site entry
    # point the authentication/marketing gateway unconditionally.
    return redirect(url_for('auth.landing'))

from flask_app.models import CommunityPost

@app.route('/community', methods=['GET', 'POST'])
def community():
    user_id = session.get('user_id')
    # Collect flashed messages but only keep categories appropriate for the community page.
    # This avoids showing unrelated flashes (for example, a login-success flash)
    # while still allowing warnings/errors/infos from community actions to appear.
    community_messages = []
    try:
        flashed = get_flashed_messages(with_categories=True)
        # Allow typical UI categories for community actions, but exclude 'auth' flashes
        allowed_categories = {'danger', 'warning', 'info', 'success'}
        community_messages = [(cat, msg) for cat, msg in flashed if cat in allowed_categories and cat != 'auth']
    except Exception:
        community_messages = []
    user = None
    posts = []
    search_query = request.args.get('search', '').strip()
    if user_id:
        user = User.query.get(user_id)
        if user and user.state:
            # Handle new post submission
            if request.method == 'POST' and not search_query:
                # Title column removed from DB; only process content and attachments
                content = request.form.get('content')
                image_url = video_url = audio_url = None
                image = request.files.get('image')
                audio = request.files.get('audio')
                video = request.files.get('video')
                if image and image.filename:
                    filename = secure_filename(image.filename)
                    uid = uuid.uuid4().hex
                    stored_name = f"{uid}_{filename}"
                    image_url = None
                    if S3_BUCKET:
                        image_url = upload_to_s3(image, f'community_images/{stored_name}', image.content_type)
                        if image_url is None:
                            flash('Image upload failed. Please contact admin or check S3 config.', 'danger')
                    else:
                        uploads_dir = os.path.join(os.path.dirname(__file__), 'static', 'uploads', 'community_images')
                        os.makedirs(uploads_dir, exist_ok=True)
                        save_path = os.path.join(uploads_dir, stored_name)
                        try:
                            image.stream.seek(0)
                        except Exception:
                            pass
                        image.save(save_path)
                        image_url = url_for('static', filename=f'uploads/community_images/{stored_name}')
                        # persist metadata in DB Uploads table
                        try:
                            from flask_app.models import Upload
                            upload = Upload(
                                stored_name=stored_name,
                                original_name=filename,
                                user_id=user.id if user else None,
                                upload_type='community_image',
                                url=image_url
                            )
                            db.session.add(upload)
                            db.session.commit()
                        except Exception:
                            pass
                if audio and audio.filename:
                    filename = secure_filename(audio.filename)
                    uid = uuid.uuid4().hex
                    stored_name = f"{uid}_{filename}"
                    audio_url = None
                    if S3_BUCKET:
                        audio_url = upload_to_s3(audio, f'community_audio/{stored_name}', audio.content_type)
                        if audio_url is None:
                            flash('Audio upload failed. Please contact admin or check S3 config.', 'danger')
                    else:
                        uploads_dir = os.path.join(os.path.dirname(__file__), 'static', 'uploads', 'community_audio')
                        os.makedirs(uploads_dir, exist_ok=True)
                        save_path = os.path.join(uploads_dir, stored_name)
                        try:
                            audio.stream.seek(0)
                        except Exception:
                            pass
                        audio.save(save_path)
                        audio_url = url_for('static', filename=f'uploads/community_audio/{stored_name}')
                        # persist metadata in DB Uploads table
                        try:
                            from flask_app.models import Upload
                            upload = Upload(
                                stored_name=stored_name,
                                original_name=filename,
                                user_id=user.id if user else None,
                                upload_type='community_audio',
                                url=audio_url
                            )
                            db.session.add(upload)
                            db.session.commit()
                        except Exception:
                            pass
                if video and video.filename:
                    filename = secure_filename(video.filename)
                    uid = uuid.uuid4().hex
                    stored_name = f"{uid}_{filename}"
                    video_url = None
                    if S3_BUCKET:
                        video_url = upload_to_s3(video, f'community_videos/{stored_name}', video.content_type)
                        if video_url is None:
                            flash('Video upload failed. Please contact admin or check S3 config.', 'danger')
                    else:
                        uploads_dir = os.path.join(os.path.dirname(__file__), 'static', 'uploads', 'community_videos')
                        os.makedirs(uploads_dir, exist_ok=True)
                        save_path = os.path.join(uploads_dir, stored_name)
                        try:
                            video.stream.seek(0)
                        except Exception:
                            pass
                        video.save(save_path)
                        video_url = url_for('static', filename=f'uploads/community_videos/{stored_name}')
                        # persist metadata in DB Uploads table
                        try:
                            from flask_app.models import Upload
                            upload = Upload(
                                stored_name=stored_name,
                                original_name=filename,
                                user_id=user.id if user else None,
                                upload_type='community_video',
                                url=video_url
                            )
                            db.session.add(upload)
                            db.session.commit()
                        except Exception:
                            pass
                # Require content; prevent duplicates based on user_id + content
                if content:
                    if CommunityPost.query.filter_by(user_id=user.id, content=content).first():
                        flash('Duplicate post detected. You have already posted this update.', 'warning')
                    else:
                        post = CommunityPost(
                            user_id=user.id,
                            state=user.state.strip(),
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
                query = query.filter(CommunityPost.content.ilike(f'%{search_query}%'))
            posts = query.order_by(CommunityPost.created_at.desc()).all()
            # Attach like count and comments to each post
            for post in posts:
                from flask_app.models import CommunityLike, CommunityComment
                post.likes_count = CommunityLike.query.filter_by(post_id=post.id).count()
                post.comments = CommunityComment.query.filter_by(post_id=post.id).order_by(CommunityComment.created_at.asc()).all()
    return render_template('community.html', user=user, posts=posts, flashed_messages=community_messages)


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


@app.route('/community/post/<int:post_id>')
def view_post(post_id):
    user_id = session.get('user_id')
    user = None
    post = CommunityPost.query.get(post_id)
    if not post:
        flash('Post not found.', 'warning')
        return redirect(url_for('community'))
    if user_id:
        user = User.query.get(user_id)
    # Attach likes and comments
    from flask_app.models import CommunityLike, CommunityComment
    post.likes_count = CommunityLike.query.filter_by(post_id=post.id).count()
    post.comments = CommunityComment.query.filter_by(post_id=post.id).order_by(CommunityComment.created_at.asc()).all()
    return render_template('community_post.html', user=user, post=post)


@app.route('/community/post/delete', methods=['POST'])
def delete_post():
    user_id = session.get('user_id')
    post_id = request.form.get('post_id')
    if not user_id:
        flash('You must be logged in to delete a post.', 'danger')
        return redirect(url_for('community'))
    post = CommunityPost.query.get(post_id)
    if not post:
        flash('Post not found.', 'warning')
        return redirect(url_for('community'))
    if post.user_id != user_id:
        flash('You are not authorized to delete this post.', 'danger')
        return redirect(url_for('community'))
    # remove likes and comments first
    from flask_app.models import CommunityLike, CommunityComment
    try:
        CommunityLike.query.filter_by(post_id=post.id).delete()
        CommunityComment.query.filter_by(post_id=post.id).delete()
        db.session.delete(post)
        db.session.commit()
        flash('Post deleted.', 'success')
    except Exception:
        db.session.rollback()
        flash('Failed to delete post. Please try again.', 'danger')
    return redirect(url_for('community'))


@app.route('/community/comment/edit', methods=['POST'])
def edit_comment():
    user_id = session.get('user_id')
    comment_id = request.form.get('comment_id')
    content = request.form.get('content')
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    if not user_id:
        msg = 'You must be logged in to edit a comment.'
        if is_ajax:
            return {'success': False, 'message': msg}, 401
        flash(msg, 'danger')
        return redirect(url_for('community'))
    comment = None
    from flask_app.models import CommunityComment
    comment = CommunityComment.query.get(comment_id)
    if not comment:
        if is_ajax:
            return {'success': False, 'message': 'Comment not found.'}, 404
        flash('Comment not found.', 'warning')
        return redirect(url_for('community'))
    if comment.user_id != user_id:
        if is_ajax:
            return {'success': False, 'message': 'Not authorized.'}, 403
        flash('You are not authorized to edit this comment.', 'danger')
        return redirect(url_for('community'))
    if not content or not content.strip():
        if is_ajax:
            return {'success': False, 'message': 'Comment cannot be empty.'}, 400
        flash('Comment cannot be empty.', 'warning')
        return redirect(url_for('community'))
    try:
        comment.content = content.strip()
        db.session.commit()
        if is_ajax:
            return {'success': True, 'comment': {'id': comment.id, 'content': comment.content, 'created_at': comment.created_at.strftime('%Y-%m-%d %H:%M')}}, 200
        flash('Comment updated.', 'success')
    except Exception:
        db.session.rollback()
        if is_ajax:
            return {'success': False, 'message': 'Failed to update comment.'}, 500
        flash('Failed to update comment.', 'danger')
    return redirect(url_for('community'))


@app.route('/community/comment/delete', methods=['POST'])
def delete_comment():
    user_id = session.get('user_id')
    comment_id = request.form.get('comment_id')
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    if not user_id:
        msg = 'You must be logged in to delete a comment.'
        if is_ajax:
            return {'success': False, 'message': msg}, 401
        flash(msg, 'danger')
        return redirect(url_for('community'))
    from flask_app.models import CommunityComment
    comment = CommunityComment.query.get(comment_id)
    if not comment:
        if is_ajax:
            return {'success': False, 'message': 'Comment not found.'}, 404
        flash('Comment not found.', 'warning')
        return redirect(url_for('community'))
    if comment.user_id != user_id:
        if is_ajax:
            return {'success': False, 'message': 'Not authorized.'}, 403
        flash('You are not authorized to delete this comment.', 'danger')
        return redirect(url_for('community'))
    try:
        db.session.delete(comment)
        db.session.commit()
        if is_ajax:
            return {'success': True}, 200
        flash('Comment deleted.', 'success')
    except Exception:
        db.session.rollback()
        if is_ajax:
            return {'success': False, 'message': 'Failed to delete comment.'}, 500
        flash('Failed to delete comment.', 'danger')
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
            # include the commenter's username and photo so the frontend can render it immediately
            try:
                user_obj = User.query.get(user_id)
                username = user_obj.username if user_obj and getattr(user_obj, 'username', None) else None
                display_name = display_name_for_user(user_obj)
                if user_obj and getattr(user_obj, 'photo', None):
                    photo_url = user_obj.photo
                else:
                    try:
                        photo_url = url_for('static', filename='images/default-avatar.svg')
                    except Exception:
                        photo_url = ''
            except Exception:
                username = None
                display_name = None
                photo_url = ''

            return {
                'success': True,
                'message': msg,
                'comment': {
                    'user_id': user_id,
                    'username': username,
                    'display_name': display_name,
                    'photo': photo_url,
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
        # dark mode preference (checkbox)
        dark_mode_flag = request.form.get('dark_mode')
        # Handle avatar upload
        avatar = request.files.get('avatar')
        if avatar and getattr(avatar, 'filename', None):
            filename = secure_filename(avatar.filename)
            # prefix with UUID to avoid collisions and keep mapping metadata
            uid = uuid.uuid4().hex
            stored_name = f"{uid}_{filename}"
            # If S3 is configured, upload there; otherwise save to local static/uploads
            avatar_url = None
            if S3_BUCKET:
                avatar_url = upload_to_s3(avatar, f'avatars/{stored_name}', avatar.content_type)
            else:
                uploads_dir = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
                os.makedirs(uploads_dir, exist_ok=True)
                save_path = os.path.join(uploads_dir, stored_name)
                try:
                    avatar.stream.seek(0)
                except Exception:
                    pass
                avatar.save(save_path)
                # URL path for templates
                avatar_url = url_for('static', filename=f'uploads/{stored_name}')
                # persist metadata in DB
                try:
                    from flask_app.models import Upload
                    upload = Upload(
                        stored_name=stored_name,
                        original_name=filename,
                        user_id=getattr(user, 'id', None),
                        upload_type='avatar',
                        url=avatar_url
                    )
                    db.session.add(upload)
                    db.session.commit()
                except Exception:
                    pass
            if avatar_url:
                user.photo = avatar_url
        # Apply dark mode preference
        try:
            user.dark_mode = True if dark_mode_flag else False
        except Exception:
            pass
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
    # Allow binding to all interfaces so devices on the same LAN can reach the dev server.
    # Respect optional environment variables for host/port/debug for flexibility.
    host = os.getenv('FLASK_RUN_HOST', '0.0.0.0')
    port = int(os.getenv('FLASK_RUN_PORT', '5000'))
    debug = os.getenv('FLASK_DEBUG', '1') in ('1', 'true', 'True')
    app.run(host=host, port=port, debug=debug)
