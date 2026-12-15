"""Probe a running HTTPS Nginx/app stack with a trusted test certificate."""
import http.cookiejar,json,os,ssl,sys,urllib.request,urllib.error,urllib.parse
ctx=ssl.create_default_context(cafile=sys.argv[1])
jar=http.cookiejar.CookieJar()
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args): return None
opener=urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx),
    urllib.request.HTTPCookieProcessor(jar),NoRedirect())
def request(path,secure=True,data=None,json_data=None):
    port=os.environ.get('STATEMENTS_SMOKE_HTTPS_PORT','443') if secure else os.environ.get('STATEMENTS_SMOKE_HTTP_PORT','80')
    url=('https' if secure else 'http')+'://127.0.0.1:'+port+path
    headers={'Host':'statements.soft-projects.io'}
    if json_data is not None:
        data=json.dumps(json_data).encode()
        headers['Content-Type']='application/json'
    req=urllib.request.Request(url,data=data,headers=headers)
    try: return opener.open(req,timeout=120)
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
# Exercise Node + patched Qt and persistent SQLite under the actual service sandbox.
samples=json.load(request('/api/banks/swedbank/samples'))
sample=next(s for s in samples if s['kind']=='json')
data=json.load(request('/api/banks/swedbank/samples/'+sample['id']))
preview=request('/api/native/preview',json_data={'bank_id':'swedbank','data':data})
assert preview.status==201,preview.read()
pdf=request(json.load(preview)['pdf_url'])
assert pdf.status==200 and pdf.read().startswith(b'%PDF-')
# Rate limiting applies to login POSTs while ordinary page loads remain available.
statuses=[request('/login',data=b'user=invalid&password=invalid').status for _ in range(14)]
assert 429 in statuses,statuses
assert request('/login').status==200
print('Nginx: TLS, redirect, ACME, protected files, login, secure session, native PDF and rate limit passed')
