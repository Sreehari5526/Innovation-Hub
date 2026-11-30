COLLEGE INNOVATION HUB — SETUP GUIDE

IMPORTANT
1. Make a backup copy of your old IdeaBox project folder first.
2. Keep your existing ideabox.db file. Do not delete it.
3. Put the files from this ZIP into your project folder, allowing the new templates/static files to be added.
4. If your old app.py is needed, keep a backup named app_old.py.

FEATURES
- Existing registration/login and password hashing
- Submit, search, filter, vote for and delete ideas
- Comments on ideas
- Bookmarks
- Student dashboard and editable profile
- Project showcase and teammate discovery
- Competitions/events
- Admin page to add events and manage admin permissions

RUN IN VS CODE (Windows)
Open the project folder in VS Code, then open Terminal > New Terminal.

Create and activate a virtual environment (optional but recommended):
    py -m venv .venv
    .venv\Scripts\activate

Install dependencies:
    py -m pip install -r requirements.txt

Run:
    py app.py

Open the local address printed in the terminal, usually:
    http://127.0.0.1:5000

ADMIN ACCESS
For safety, registering a normal account does not make it an admin. To promote an account:
1. Stop the app.
2. Open a Python terminal in the project folder:
       py
3. Run:
       from app import app, db, User
       with app.app_context():
           u = User.query.filter_by(username="YOUR_USERNAME").first()
           u.is_admin = True
           db.session.commit()
       exit()
4. Restart the app and sign in again.

DATABASE NOTES
The app keeps the existing User, Idea and Vote table structures and creates additional tables for profiles, comments, bookmarks, projects and competitions. Back up ideabox.db before first run. If your old database used a different filename, adjust SQLALCHEMY_DATABASE_URI in app.py to match it.

DEPLOYMENT SECURITY
Before publishing online, set a strong SECRET_KEY environment variable and configure a persistent production database. Do not use Flask's debug server for a public deployment.
