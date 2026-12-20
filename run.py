"""Entry point for running Cloud Storage Explorer."""
import os
from app import create_app

app = create_app(os.getenv("FLASK_ENV", "development"))

if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("DEBUG", "True").strip().lower() in {"1", "true", "yes"}
    print(f"Starting Cloud Storage Explorer on http://{host}:{port}")
    app.run(host=host, port=port, debug=debug)
