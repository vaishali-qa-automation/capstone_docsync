"""Sample Flask application used to demonstrate docsync."""

from flask import Flask

app = Flask(__name__)


@app.route("/users", methods=["GET", "POST"])
def users():
    """List users or create a new one."""
    return "users"


@app.get("/health")
def health():
    return "ok"
