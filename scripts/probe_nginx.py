"""Probe a running HTTPS Nginx/app stack with a trusted test certificate."""
import http.cookiejar,json,ssl,sys,urllib.request,urllib.error,urllib.parse
ctx=ssl.create_default_context(cafile=sys.argv[1])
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
r=request('/login',data=urllib.parse.urlencode({'user':'smoke','password':sys.argv[2]}).encode())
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
