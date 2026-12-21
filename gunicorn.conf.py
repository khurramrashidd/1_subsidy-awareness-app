"""Gunicorn settings, read automatically by `gunicorn app:app` (Render's start
command is unchanged). One process with threads fits Render's free 512 MB, and
threads let other visitors browse while one waits for a slow AI answer."""

import os

bind = f"0.0.0.0:{os.environ.get('PORT', '10000')}"
workers = int(os.environ.get("WEB_CONCURRENCY", "1"))
worker_class = "gthread"
threads = int(os.environ.get("GUNICORN_THREADS", "8"))
timeout = 120
graceful_timeout = 30
keepalive = 5
accesslog = "-"
access_log_format = '%(h)s "%(r)s" %(s)s %(b)s %(M)sms'
