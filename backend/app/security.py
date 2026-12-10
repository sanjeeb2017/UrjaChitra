import hashlib
import hmac
import os
import secrets
import sqlite3
import time
from fastapi import HTTPException, Request

def db():
    conn=sqlite3.connect(os.getenv('APP_DATABASE','urjachitra.sqlite3'),timeout=10)
    conn.row_factory=sqlite3.Row
    return conn

def password_hash(password, salt=None):
    salt=salt or secrets.token_hex(16)
    value=hashlib.scrypt(password.encode(),salt=salt.encode(),n=16384,r=8,p=1).hex()
    return salt+':'+value

def verify(password, encoded):
    return hmac.compare_digest(password_hash(password,encoded.split(':')[0]),encoded)

def init_db():
    with db() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL, phone TEXT UNIQUE NOT NULL, password TEXT NOT NULL, role TEXT NOT NULL, meter TEXT, consent INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id TEXT NOT NULL, expires REAL NOT NULL, csrf TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS tickets(id TEXT PRIMARY KEY, user_id TEXT NOT NULL, meter TEXT, category TEXT NOT NULL, description TEXT NOT NULL, urgency TEXT NOT NULL, status TEXT NOT NULL, created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS acknowledgements(meter TEXT NOT NULL, alert TEXT NOT NULL, status TEXT NOT NULL, PRIMARY KEY(meter,alert));
        CREATE TABLE IF NOT EXISTS login_attempts(identity TEXT NOT NULL, attempted REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS budgets(user_id TEXT NOT NULL, mode TEXT NOT NULL, amount REAL NOT NULL, PRIMARY KEY(user_id,mode));
        CREATE TABLE IF NOT EXISTS planned_outages(id TEXT PRIMARY KEY, mode TEXT NOT NULL, created_by TEXT NOT NULL, payload TEXT NOT NULL);
        ''')
        if os.getenv('DATA_MODE','demo')=='demo':
            for role,name,email,phone,meter in [('consumer','Aarav Sharma','consumer@demo.urja','9000000001','MTR-1042'),('operator','Priya Desai','operator@demo.urja','9000000002',None)]:
                c.execute('INSERT OR IGNORE INTO users VALUES(?,?,?,?,?,?,?,?)',(role,name,email,phone,password_hash('Demo@12345'),role,meter,1))

def current_user(request:Request):
    token=request.cookies.get('urja_session','')
    digest=hashlib.sha256(token.encode()).hexdigest()
    with db() as c:
        row=c.execute('SELECT u.*, s.csrf FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=? AND s.expires>?',(digest,time.time())).fetchone()
    if not row: raise HTTPException(401,'Please sign in to continue.')
    if os.getenv('DATA_MODE','demo')!='demo' and (row['id'] in ('consumer','operator') or row['id'].startswith('demo-')):
        raise HTTPException(403,'Demo identities cannot access live data.')
    if request.method not in ('GET','HEAD','OPTIONS') and not hmac.compare_digest(request.headers.get('X-CSRF-Token',''),row['csrf']):
        raise HTTPException(403,'Your session verification failed. Refresh and try again.')
    return dict(row)

def public_user(user):
    return {k:user.get(k) for k in ('id','name','email','role','meter','csrf')}

def require_operator(user):
    if user['role'] not in ('operator','admin'): raise HTTPException(403,'Operator access required.')

def authorize_meter(user, meter=None):
    target=meter or user['meter']
    if user['role']=='consumer' and target!=user['meter']: raise HTTPException(403,'This account is not available to you.')
    if not target: raise HTTPException(409,'A verified meter must be linked to this account. Contact your utility.')
    return target
