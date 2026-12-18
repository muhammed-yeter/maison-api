from flask import current_app


class SiteNewsletterModel:
    def __init__(self):
        self.db = current_app.db

    def subscribe(self, email: str) -> None:
        self.db.execute(
            "IF NOT EXISTS (SELECT 1 FROM dbo.NewsletterSubscriptions WITH (UPDLOCK, HOLDLOCK) WHERE email = ?) "
            "INSERT INTO dbo.NewsletterSubscriptions (email) VALUES (?)",
            email, email,
        )

    def unsubscribe(self, email: str) -> None:
        self.db.execute("DELETE FROM dbo.NewsletterSubscriptions WHERE email = ?", email)

    def set_subscription(self, email: str, on: bool) -> None:
        (self.subscribe if on else self.unsubscribe)(email)
