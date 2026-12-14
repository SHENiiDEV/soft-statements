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
            probe = r'''
import http.cookiejar,json,ssl,sys,urllib.request,urllib.error,urllib.parse
ctx=ssl.create_default_context(cafile='/tmp/test-ca.pem')
jar=http.cookiejar.CookieJar()
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args): return None
opener=urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx),
    urllib.request.HTTPCookieProcessor(jar),NoRedirect())
def request(path,secure=True,data=None):
    url=('https' if secure else 'http')+'://127.0.0.1'+path
    req=urllib.request.Request(url,data=data,headers={'Host':'statements.soft-projects.io'})
    try: return opener.open(req,timeout=10)
    except urllib.error.HTTPError as error: return error
r=request('/',False)
assert r.status==308 and r.headers['Location']=='https://statements.soft-projects.io/'
assert request('/.well-known/acme-challenge/probe',False).read()==b'acme-ok'
assert request('/.env').status==404
assert request('/.git/config').status==404
assert request('/login').status==200
assert json.load(request('/healthz'))=={'status':'ok'}
r=request('/login',data=urllib.parse.urlencode({'user':'smoke','password':sys.argv[1]}).encode())
assert r.status==302,r.status
assert 'Secure' in r.headers['Set-Cookie']
assert list(jar) and all(c.secure for c in jar)
assert request('/').status==200
assert request('/static/editor.js').status==200
assert request('/').headers['Strict-Transport-Security']=='max-age=15552000'
# Rate limiting applies to login POSTs while ordinary page loads remain available.
statuses=[request('/login',data=b'user=invalid&password=invalid').status for _ in range(14)]
assert 429 in statuses,statuses
assert request('/login').status==200
print('Nginx: TLS, redirect, ACME, protected files, login, secure session and rate limit passed')
'''
            run('docker', 'exec', app, 'python', '-c', probe, password)
        finally:
            subprocess.run(['docker', 'rm', '-f', proxy, app], stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)


if __name__ == '__main__':
    main()
