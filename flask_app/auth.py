from werkzeug.security import generate_password_hash, check_password_hash
from flask import flash, redirect, render_template, request, session, url_for
from flask_app.models import db, User  # Ensure User model exists in models.py
from flask import Blueprint, redirect, url_for, session, request, render_template
from flask_dance.contrib.google import make_google_blueprint, google


# Blueprint for authentication routes
auth_bp = Blueprint('auth', __name__)

# Email/password signup route
@auth_bp.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        age = request.form.get('age')
        state = request.form.get('state')
        pvc_number = request.form.get('pvc_number')
        username = request.form.get('username')
        # Basic validation
        if not email or not password or not age or not username:
            flash('Email, password, age, and username are required.', 'danger')
            return render_template('signup.html')
        if int(age) < 18:
            flash('You must be at least 18 years old to sign up.', 'danger')
            return render_template('signup.html')
        # Check if user exists
        if User.query.filter_by(email=email).first():
            flash('Email already registered.', 'danger')
            return render_template('signup.html')
        if User.query.filter_by(username=username).first():
            flash('Username already taken.', 'danger')
            return render_template('signup.html')
        # Create user
        user = User(
            email=email,
            password_hash=generate_password_hash(password),
            age=age,
            state=state,
            pvc_number=pvc_number,
            is_verified=bool(pvc_number),
            username=username
        )
        db.session.add(user)
        db.session.commit()
        # Use a distinct 'auth' category so auth-related flashes can be filtered out from other pages
        flash('Signup successful! Please log in.', 'auth')
        return redirect(url_for('auth.login'))
    return render_template('signup.html')

# Email/password login route
@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        identifier = request.form.get('identifier')
        password = request.form.get('password')
        user = User.query.filter((User.email == identifier) | (User.username == identifier)).first()
        if user and check_password_hash(user.password_hash, password):
            session['user_id'] = user.id
            # Tag auth success messages with 'auth' so they don't leak into other pages like the community feed
            flash('Login successful!', 'auth')
            return redirect(url_for('state_dashboard'))
        else:
            flash('Invalid email/username or password.')
    return render_template('login.html')



# Google OAuth blueprint (replace with your credentials)
google_bp = make_google_blueprint(
    client_id="GOOGLE_CLIENT_ID",
    client_secret="GOOGLE_CLIENT_SECRET",
    scope=["profile", "email"],
    redirect_url="/login/google/authorized"
)

# Placeholder for Google login/signup

@auth_bp.route('/login/google')
def google_login():
    if not google.authorized:
        return redirect(url_for("google.login"))
    resp = google.get("/oauth2/v2/userinfo")
    if resp.ok:
        user_info = resp.json()
        # Here you would handle user info (create user, login, etc.)
        return f"Logged in as: {user_info['email']}"
    return "Failed to fetch user info from Google."

# PVC verification (state assignment) placeholder
@auth_bp.route('/verify/pvc', methods=['POST'])
def pvc_verification():
    import requests
    data = request.get_json()
    pvc_number = data.get('pvc_number')
    state = data.get('state')
    # Replace with the actual INEC or PVC API endpoint and authentication
    API_URL = "https://api.inec.gov.ng/pvc/verify"  # Example placeholder
    API_KEY = "YOUR_API_KEY"  # Replace with your real API key
    headers = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}
    payload = {"pvc_number": pvc_number, "state": state}
    try:
        response = requests.post(API_URL, json=payload, headers=headers)
        if response.status_code == 200:
            result = response.json()
            if result.get('valid'):
                return {"status": "success", "message": "PVC is valid.", "data": result}, 200
            else:
                return {"status": "fail", "message": "PVC is invalid."}, 400
        else:
            return {"status": "error", "message": "Verification service error."}, 500
    except Exception as e:
        return {"status": "error", "message": str(e)}, 500

# Secure user profile creation placeholder
@auth_bp.route('/profile/create', methods=['POST'])
def create_profile():
    # Implement secure user profile creation here
    return 'User profile creation not implemented yet.'

# Logout route
@auth_bp.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('auth.login'))


# Optional landing page for marketing / auth gateway
@auth_bp.route('/auth')
def landing():
    """Render the standalone auth/marketing landing page (auth.html)."""
    return render_template('auth.html')
