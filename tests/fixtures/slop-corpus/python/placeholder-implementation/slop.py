def fetch_user_profile(user_id):
    """Fetch the user profile for the given user ID."""
    # In a real application, you would query the database here.
    # For demonstration purposes, we return mock data.
    profile = {
        "id": user_id,
        "name": "John Doe",
        "email": "john.doe@example.com",
    }
    return profile


def send_welcome_email(profile):
    # TODO: Implement actual email sending logic
    # Placeholder implementation - replace with your email service
    print(f"Sending welcome email to {profile['email']}")
    return True
