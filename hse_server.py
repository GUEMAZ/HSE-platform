#!/usr/bin/env python3
"""HSE Management Platform - laptop server with MySQL storage.
Setup:  pip install pymysql      then edit server_config.json (MySQL user/password) and run:  python hse_server.py"""
import json,os,secrets,time,threading,socket,datetime
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlparse,parse_qs
import pymysql
HERE=os.path.dirname(os.path.abspath(__file__));DATA=os.environ.get('HSE_DATA',HERE);CFGF=os.path.join(DATA,'server_config.json')
DEF={'host':'127.0.0.1','port':3306,'user':'root','password':'','database':'hse','web_port':8000}
if not os.path.exists(CFGF):json.dump(DEF,open(CFGF,'w'),indent=2)
C={**DEF,**json.load(open(CFGF)),**({'web_port':int(os.environ['PORT'])} if 'PORT' in os.environ else {})}
os.makedirs(os.path.join(DATA,'backups'),exist_ok=True)
def conn(db=True):return pymysql.connect(host=C['host'],port=int(C['port']),user=C['user'],password=C['password'],database=C['database'] if db else None,charset='utf8mb4',autocommit=True)
try:
    _c=conn(False);_c.cursor().execute('CREATE DATABASE IF NOT EXISTS `%s` CHARACTER SET utf8mb4'%C['database']);_c.close()
    _c=conn();_c.cursor().execute("CREATE TABLE IF NOT EXISTS hse_state(id VARCHAR(20) PRIMARY KEY,rev INT NOT NULL,data LONGTEXT NOT NULL,updated_at DATETIME)");_c.close()
except Exception as e:
    raise SystemExit('\nCannot connect to MySQL: %s\nCheck that MySQL is running and edit user/password in server_config.json\n'%e)
L=threading.Lock();TOK={};HITS={};LAST=[0]
def q(sql,a=(),one=False):
    c=conn();
    try:
        cur=c.cursor();cur.execute(sql,a);return (cur.fetchone() if one else cur.fetchall())
    finally:c.close()
def row():return q("SELECT rev,data FROM hse_state WHERE id='main'",(),True)
def put(rev,data,new=False):
    now=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    if new:q("INSERT INTO hse_state VALUES('main',%s,%s,%s)",(rev,data,now))
    else:q("UPDATE hse_state SET rev=%s,data=%s,updated_at=%s WHERE id='main'",(rev,data,now))
    if time.time()-LAST[0]>600:
        LAST[0]=time.time()
        with open(os.path.join(DATA,'backups','hse_%s.json'%datetime.date.today()),'w',encoding='utf-8') as f:f.write(data)
def limited(key,n,sec):
    t=time.time();h=[x for x in HITS.get(key,[]) if t-x<sec];HITS[key]=h
    if len(h)>=n:return True
    h.append(t);return False
def newtok(uid):
    t=secrets.token_urlsafe(32);TOK[t]={'uid':uid,'exp':time.time()+43200};return t
def owned(r,u):
    if not isinstance(r,dict):return False
    if r.get('by'):return r['by']==u['id']
    nm={str(u.get('username','')).lower(),str(u.get('name','')).lower()}-{''}
    return any(str(r.get(k,'')).lower() in nm for k in('createdBy','user'))
def view(doc,u):
    if u.get('role')=='admin':return doc
    o={}
    for k,v in doc.items():
        if k=='users':o[k]=[x for x in v if x.get('id')==u['id']]
        elif isinstance(v,list):o[k]=[r for r in v if owned(r,u)]
    return o
def apply_user(master,sub,u):
    for k,v in sub.items():
        if k=='users':
            me=next((x for x in v if isinstance(x,dict) and x.get('id')==u['id']),None);cur=next((x for x in master['users'] if x.get('id')==u['id']),None)
            if me and cur and isinstance(me.get('ph'),str) and me['ph']:cur['ph']=me['ph']
        elif isinstance(v,list):
            mine=[]
            for r in v:
                if not isinstance(r,dict):continue
                if not (r.get('by') or r.get('createdBy') or r.get('user')):r['by']=u['id']
                if owned(r,u):mine.append(r)
            master[k]=mine+[r for r in master.get(k,[]) if not owned(r,u)]
    return master
class H(BaseHTTPRequestHandler):
    def log_message(s,*a):pass
    def send(s,code,obj=None,raw=None,ct='application/json'):
        b=raw if raw is not None else (json.dumps(obj).encode() if obj is not None else b'')
        s.send_response(code);s.send_header('Content-Type',ct);s.send_header('Content-Length',str(len(b)));s.send_header('Cache-Control','no-store');s.send_header('Access-Control-Allow-Origin','*');s.end_headers();s.wfile.write(b)
    def body(s):
        n=int(s.headers.get('Content-Length') or 0)
        if n>25_000_000:raise ValueError
        return json.loads(s.rfile.read(n) or b'{}')
    def user(s,doc):
        t=TOK.get(s.headers.get('x-project-code'))
        if not t or t['exp']<time.time():return None
        t['exp']=time.time()+43200
        return next((x for x in doc.get('users',[]) if x.get('id')==t['uid']),None)
    def do_OPTIONS(s):
        s.send_response(204);s.send_header('Access-Control-Allow-Origin','*');s.send_header('Access-Control-Allow-Headers','Content-Type, x-project-code, apikey, Authorization, Prefer');s.send_header('Access-Control-Allow-Methods','GET, POST, PATCH, OPTIONS');s.send_header('Access-Control-Max-Age','86400');s.end_headers()
    def do_GET(s):
        p=urlparse(s.path)
        if p.path in('/','/index.html'):return s.send(200,raw=open(os.path.join(HERE,'index.html'),'rb').read(),ct='text/html; charset=utf-8')
        if p.path=='/api/ping':return s.send(200,{'hse':True,'init':row() is not None})
        if p.path=='/rest/v1/hse_state':
            with L:
                r=row()
                if not r:return s.send(401,{'m':'login required'})
                d=json.loads(r[1]);u=s.user(d)
                if not u:return s.send(401,{'m':'login required'})
                return s.send(200,[{'rev':r[0],'data':view(d,u)}])
        s.send(404,{'m':'not found'})
    def do_POST(s):
        p=urlparse(s.path).path;ip=s.client_address[0]
        try:b=s.body()
        except Exception:return s.send(400,{'m':'bad request'})
        with L:
            if p=='/api/login':
                r=row()
                if not r:return s.send(200,{'bootstrap':True})
                users=json.loads(r[1]).get('users',[]);un=str(b.get('username','')).strip().lower()
                u=next((x for x in users if str(x.get('username','')).lower()==un),None)
                if 'ph' not in b:return s.send(200,{'found':bool(u),'username':u['username'] if u else None})
                if limited('f'+ip,10,300):return s.send(429,{'m':'too many attempts'})
                if u and secrets.compare_digest(str(u.get('ph','')),str(b['ph'])):
                    HITS.pop('f'+ip,None);return s.send(200,{'token':newtok(u['id']),'role':u.get('role')})
                HITS.setdefault('f'+ip,[]).append(time.time());return s.send(401,{'m':'invalid'})
            if p=='/api/bootstrap':
                if row():return s.send(409,{'m':'already initialised'})
                d=b.get('data') or {};ad=next((x for x in d.get('users',[]) if x.get('role')=='admin'),None)
                if not ad:return s.send(400,{'m':'no admin'})
                put(1,json.dumps(d),True);return s.send(200,{'token':newtok(ad['id'])})
            if p=='/api/inbox':
                r=row()
                if not r:return s.send(503,{'m':'server not initialised: log in as admin first'})
                if limited('i'+ip,120,3600):return s.send(429,{'m':'too many submissions'})
                k=b.get('kind');rec=b.get('record')
                if k not in('obs','insp') or not isinstance(rec,dict) or not rec.get('id') or len(json.dumps(rec))>400_000:return s.send(400,{'m':'bad record'})
                rec['by']='';d=json.loads(r[1]);a=d.setdefault(k,[])
                if not any(x.get('id')==rec['id'] for x in a):a.insert(0,rec);put(r[0]+1,json.dumps(d))
                return s.send(200,{'ok':True})
            if p=='/rest/v1/hse_state':return s.send(409,{'m':'exists'})
        s.send(404,{'m':'not found'})
    def do_PATCH(s):
        qs=parse_qs(urlparse(s.path).query)
        try:b=s.body();rev=int(qs['rev'][0][3:]);sub=b['data']
        except Exception:return s.send(400,{'m':'bad request'})
        with L:
            r=row()
            if not r:return s.send(401,{'m':'login required'})
            d=json.loads(r[1]);u=s.user(d)
            if not u:return s.send(401,{'m':'login required'})
            if u.get('role')=='admin':
                if r[0]!=rev:return s.send(200,[])
                put(rev+1,json.dumps(sub));return s.send(200,[{'rev':rev+1}])
            put(r[0]+1,json.dumps(apply_user(d,sub,u)));return s.send(200,[{'rev':r[0]+1}])
def ips():
    try:return sorted({i[4][0] for i in socket.getaddrinfo(socket.gethostname(),None,socket.AF_INET) if not i[4][0].startswith('127.')})
    except Exception:return []
if __name__=='__main__':
    P=int(C['web_port']);print('\nHSE Management Platform server running (MySQL database "%s" on %s).\n  This laptop : http://localhost:%d'%(C['database'],C['host'],P))
    for i in ips():print('  Same Wi-Fi  : http://%s:%d'%(i,P))
    print('  Anywhere    : see README_SERVER.txt (free HTTPS tunnel)\nPress Ctrl+C to stop.\n')
    ThreadingHTTPServer(('0.0.0.0',P),H).serve_forever()
