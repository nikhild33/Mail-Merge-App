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

from waitress import serve
from merge.wsgi import application

if __name__ == '__main__':
    HOST = '0.0.0.0'   # Accept connections from all LAN devices
    PORT = 8002
    THREADS = 8         # Adjust based on expected concurrent users

    print(f"Starting Mail Merge server on http://{HOST}:{PORT}")
    print("Press Ctrl+C to stop server.\n")

    serve(application, host=HOST, port=PORT, threads=THREADS)