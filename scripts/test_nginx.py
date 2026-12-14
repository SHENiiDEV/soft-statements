"""Exercise the shipped Nginx configs against a production app image using Docker."""
import pathlib
import secrets
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(*args, **kwargs):
    return subprocess.run(args, check=True, text=True, **kwargs)


def main():
    image = sys.argv[1] if len(sys.argv) > 1 else 'soft-statements:test'
    app = 'statements-app-' + secrets.token_hex(4)
    proxy = app + '-nginx'
    password = secrets.token_urlsafe(24)
    with tempfile.TemporaryDirectory(prefix='statements-nginx-') as directory:
        temp = pathlib.Path(directory)
        temp.chmod(0o755)
        challenge = temp / '.well-known/acme-challenge'
        challenge.mkdir(parents=True)
        (challenge / 'probe').write_text('acme-ok')
        # Bound test workers even on CI/Docker hosts reporting many CPU cores.
        (temp / 'nginx.conf').write_text('''
worker_processes 2;
events { worker_connections 128; }
http {
    include /etc/nginx/mime.types;
    include /etc/nginx/conf.d/*.conf;
}
''')
        run('openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1',
            '-subj', '/CN=statements.soft-projects.io',
            '-addext', 'subjectAltName=DNS:statements.soft-projects.io,IP:127.0.0.1',
            '-keyout', str(temp / 'privkey.pem'), '-out', str(temp / 'fullchain.pem'),
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        nginx_mounts = [
            '-v', f'{temp / "nginx.conf"}:/etc/nginx/nginx.conf:ro',
            '-v', f'{ROOT / "deploy/nginx-proxy.conf"}:/etc/nginx/snippets/statements-proxy.conf:ro',
            '-v', f'{temp}:/etc/letsencrypt/live/statements.soft-projects.io:ro',
            '-v', f'{temp}:/var/lib/letsencrypt:ro',
        ]
        # Bootstrap must load before a certificate exists.
        run('docker', 'run', '--rm', '-v',
            f'{ROOT / "deploy/nginx-http.conf"}:/etc/nginx/conf.d/default.conf:ro',
            'nginx:stable-alpine', 'nginx', '-t')
        try:
            run('docker', 'run', '-d', '--name', app,
                '-e', 'APP_ENV=production', '-e', 'DEMO_USER=smoke',
                '-e', f'DEMO_PASSWORD={password}', '-e', f'SECRET_KEY={secrets.token_hex(32)}',
                '-e', 'COOKIE_SECURE=1', '-e', 'TRUST_PROXY=1',
                '-v', f'{temp / "fullchain.pem"}:/tmp/test-ca.pem:ro', image,
                stdout=subprocess.DEVNULL)
            # Share only the test app's private network namespace: no published ports.
            run('docker', 'run', '-d', '--name', proxy, '--network', f'container:{app}',
                *nginx_mounts, '-v',
                f'{ROOT / "deploy/nginx.conf"}:/etc/nginx/conf.d/default.conf:ro',
                'nginx:stable-alpine', stdout=subprocess.DEVNULL)
            run('docker', 'exec', proxy, 'nginx', '-t')
            for attempt in range(30):
                ready = subprocess.run(['docker', 'exec', app, 'python', '-c',
                    'import urllib.request; urllib.request.urlopen("http://127.0.0.1:5050/healthz",timeout=2)'],
                    capture_output=True)
                if ready.returncode == 0:
                    break
                time.sleep(1)
            else:
                raise RuntimeError('Application did not become ready')
            probe = (ROOT / "scripts/probe_nginx.py").read_text()
            run('docker', 'exec', app, 'python', '-c', probe, '/tmp/test-ca.pem', password)
        finally:
            subprocess.run(['docker', 'rm', '-f', proxy, app], stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)


if __name__ == '__main__':
    main()
