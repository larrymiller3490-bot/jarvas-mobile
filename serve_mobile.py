import os

from waitress import serve

from app_server import create_app


if __name__ == "__main__":
    serve(
        create_app(),
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8080")),
        threads=8,
    )
