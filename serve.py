"""
LAN deployment entry point using Waitress.

Usage:
    python serve.py

The app will be accessible to all devices on the office network at:
    http://<this-machine-LAN-IP>:8000

Before running for the first time:
    pip install -r requirements.txt
    python manage.py collectstatic --noinput
    python manage.py migrate
"""

import os
import signal
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'merge.settings')
django.setup()

from waitress import serve
from merge.wsgi import application


def clear_all_sessions():
    """Delete all sessions from DB — forces every user to log in again."""
    try:
        from django.contrib.sessions.models import Session
        count = Session.objects.count()
        Session.objects.all().delete()
        print(f" Sessions cleared ({count} active session(s) logged out).")
    except Exception as e:
        print(f" Could not clear sessions: {e}")


def handle_shutdown(signum, frame):
    """Called when server is stopped via Ctrl+C or kill signal."""
    print("\n Shutting down server...")
    clear_all_sessions()
    print(" All users have been logged out.")
    print(" Server stopped.\n")
    raise SystemExit(0)


# Register shutdown signals
signal.signal(signal.SIGINT, handle_shutdown)   # Ctrl+C
signal.signal(signal.SIGTERM, handle_shutdown)  # kill / system shutdown


if __name__ == '__main__':
    HOST = '0.0.0.0'   # Accept connections from all LAN devices
    PORT = 8002
    THREADS = 8         # Adjust based on expected concurrent users

    # Clear any leftover sessions from previous run
    print(" Clearing leftover sessions from previous run...")
    clear_all_sessions()

    print(f" Starting Mail Merge server on http://{HOST}:{PORT}")
    print(" Press Ctrl+C to stop.\n")

    serve(application, host=HOST, port=PORT, threads=THREADS)