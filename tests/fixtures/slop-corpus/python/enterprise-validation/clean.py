def has_valid_email(user):
    email = user.get("email") if isinstance(user, dict) else None
    return isinstance(email, str) and "@" in email
