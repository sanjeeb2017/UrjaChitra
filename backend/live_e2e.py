"""Run browser validation with temporary local identities and read-only warehouse access.

Temporary application users, sessions and test tickets are deleted in finally.
No passwords, tokens, customer records or screenshots are written to test reports.
"""
import logging
import argparse
import os
from pathlib import Path
import secrets
import shutil
import subprocess
from backend.app.main import repository
from backend.app.security import db, init_db, password_hash
from backend.app.ticket_store import ticket_store

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--spec',choices=['live.spec.ts','location.spec.ts','tickets.spec.ts','bills.spec.ts','planning.spec.ts','profile.spec.ts'],default='live.spec.ts')
    args=parser.parse_args()
    logging.disable(logging.CRITICAL)
    repo=repository()
    if repo.mode!='databricks':raise SystemExit('Live mode required.')
    latest=repo.reference_date().isoformat()
    meters=repo.db.query('SELECT meter_code FROM gold_meter_interval_consumption WHERE usage_date = ? AND is_target_withheld = false AND kwh_import IS NOT NULL LIMIT 1',(latest,))
    if not meters:raise SystemExit('No source readings available for live validation.')
    meter=meters[0]['meter_code']
    if not repo.profile(meter):raise SystemExit('Selected meter has no serving profile.')
    init_db()
    ids=[]
    environment=os.environ.copy()
    nonce=secrets.token_hex(5)
    try:
        for role in ('consumer','operator'):
            uid='validation-'+secrets.token_hex(12)
            email=f'{role}-{nonce}@validation.invalid'
            password=secrets.token_urlsafe(24)
            phone='9'+''.join(str(secrets.randbelow(10)) for _ in range(12))
            with db() as c:
                c.execute('INSERT INTO users VALUES(?,?,?,?,?,?,?,?)',(uid,'Validation '+role.title(),email,phone,password_hash(password),role,meter if role=='consumer' else None,1))
            ids.append(uid)
            environment['LIVE_'+role.upper()+'_EMAIL']=email
            environment['LIVE_'+role.upper()+'_PASSWORD']=password
        environment['LIVE_READING_DATE']=latest
        result=subprocess.run([shutil.which('npx.cmd') or 'npx','playwright','test',args.spec],cwd=Path(__file__).resolve().parents[1]/'frontend',env=environment)
        if result.returncode==0 and args.spec=='tickets.spec.ts':
            import json
            store=ticket_store()
            records=store.list({'id':ids[0],'role':'consumer'})
            assert len(records)==1 and records[0]['status']=='Resolved'
            folder=store._folder(records[0]['customer'])
            assert (folder/'customer.json').is_file()
            saved=json.loads((folder/(records[0]['id']+'.json')).read_text(encoding='utf-8'))
            assert saved['status']=='Resolved' and len(saved['history'])==2
            with db() as c:assert c.execute('SELECT COUNT(*) FROM tickets WHERE user_id=?',(ids[0],)).fetchone()[0]==0
            print('Verified customer/ticket JSON files and resolved status on disk; no new SQLite ticket rows.')
        return result.returncode
    finally:
        ticket_store().remove_validation_records(ids)
        from backend.app.billing import contact_path
        for uid in ids:contact_path(uid).unlink(missing_ok=True)
        with db() as c:
            for uid in ids:
                c.execute('DELETE FROM sessions WHERE user_id=?',(uid,))
                c.execute('DELETE FROM tickets WHERE user_id=?',(uid,))
                c.execute('DELETE FROM budgets WHERE user_id=?',(uid,))
                c.execute('DELETE FROM users WHERE id=?',(uid,))
        print('Temporary live-validation accounts, sessions and tickets removed.')

if __name__=='__main__':raise SystemExit(main())
