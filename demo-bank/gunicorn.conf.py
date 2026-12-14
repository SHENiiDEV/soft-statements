import os
bind='0.0.0.0:5050'
workers=int(os.environ.get('WEB_WORKERS','2'))
# PyMuPDF runs in separate synchronous processes, not concurrent Python threads.
worker_class='sync'
threads=1
timeout=180
graceful_timeout=180
accesslog='-'
errorlog='-'
max_requests=1000
max_requests_jitter=100
