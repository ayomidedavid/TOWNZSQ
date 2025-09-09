
import pymysql
pymysql.install_as_MySQLdb()
from flask import Flask, render_template, request
from auth import auth_bp, google_bp, apple_bp
from models import db
from config import Config

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)
app.register_blueprint(auth_bp)
app.register_blueprint(google_bp, url_prefix="/login")
app.register_blueprint(apple_bp, url_prefix="/login")


import os
import pandas as pd
# Load leaders data from CSV
CSV_PATH = os.path.join(os.path.dirname(__file__), 'final data template.csv')
df_leaders = pd.read_csv(CSV_PATH)

@app.route('/state-dashboard', methods=['GET'])
def state_dashboard():
    state = request.args.get('state', '').strip().lower()
    leaders = None
    if state:
        filtered = df_leaders[df_leaders['State'].str.lower() == state]
        if not filtered.empty:
            leaders = [
                {
                    'role': row['Office '],
                    'name': row['Name'],
                    'party': row['Party'],
                    'year': row['Year of Election'],
                    'constituency': row['Constituency'],
                    'photo': row['Photo']
                }
                for _, row in filtered.iterrows()
            ]
    return render_template('state_dashboard.html', state=state, leaders=leaders)



@app.route('/')
def home():
    return render_template('auth.html')


# TODO: Configure OAuth for Google/Apple, implement PVC verification, and secure user profile creation.
if __name__ == '__main__':
    app.run(debug=True)
