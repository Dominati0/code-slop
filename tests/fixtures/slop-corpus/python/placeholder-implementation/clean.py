def fetch_user_profile(db, user_id):
    row = db.execute("SELECT id, name, email FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None:
        raise LookupError(f"no user {user_id}")
    return {"id": row[0], "name": row[1], "email": row[2]}


def send_welcome_email(mailer, profile):
    mailer.send(to=profile["email"], subject="Welcome", body=f"Hello {profile['name']}!")
