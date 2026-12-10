"""Local ticket repository. Replace this interface with a database adapter later."""
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from threading import RLock
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[2]
_lock=RLock()


class FileTicketStore:
    def __init__(self):
        configured=Path(os.getenv('TICKET_DIRECTORY','ticket'))
        self.root=(configured if configured.is_absolute() else ROOT/configured).resolve()
        self.mode=os.getenv('DATA_MODE','demo')
        self.root.mkdir(parents=True,exist_ok=True)

    def _safe(self,path):
        resolved=path.resolve()
        if not resolved.is_relative_to(self.root):raise ValueError('Invalid ticket storage path')
        return resolved

    def _folder(self,customer):
        meter=str(customer.get('meter') or 'unlinked')
        label=re.sub(r'[^A-Za-z0-9_-]','_',meter)[:40] or 'unlinked'
        identity='user:'+str(customer['user_id']) if customer.get('user_id') else 'meter:'+self.mode+':'+meter
        suffix=hashlib.sha256(identity.encode()).hexdigest()[:12]
        return self._safe(self.root/f'customer-{label}-{suffix}')

    def _write(self,path,data):
        path=self._safe(path)
        path.parent.mkdir(parents=True,exist_ok=True)
        temporary=None
        try:
            with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,prefix='.ticket-',suffix='.tmp',delete=False) as f:
                temporary=Path(f.name)
                json.dump(data,f,ensure_ascii=False,indent=2,allow_nan=False)
                f.write('\n');f.flush();os.fsync(f.fileno())
            os.replace(temporary,path)
        finally:
            if temporary is not None and temporary.exists():temporary.unlink()

    def _records(self):
        for path in self.root.glob('customer-*/UC-*.json'):
            path=self._safe(path)
            with path.open(encoding='utf-8') as f:record=json.load(f)
            if record.get('data_mode')==self.mode:yield path,record

    def list(self,user):
        with _lock:
            rows=[record for _,record in self._records()
                  if user['role'] in ('operator','admin') or record['user_id']==user['id']]
            return sorted(rows,key=lambda r:r['created'],reverse=True)

    def get(self,reference):
        if not re.fullmatch(r'UC-[A-F0-9]{8,32}',reference):return None
        with _lock:
            return next((record for _,record in self._records() if record['id']==reference),None)

    def create(self,item,customer,actor):
        if not re.fullmatch(r'UC-[A-F0-9]{8,32}',item['id']):raise ValueError('Invalid ticket reference')
        # Explicit allowlist: never persist a password hash, session, token or secret.
        contact={k:customer.get(k) for k in ('user_id','name','email','phone','meter','account')}
        record={**item,'schema_version':1,'data_mode':self.mode,'customer':contact,
                'submitted_by':{'user_id':actor['id'],'role':actor['role']},
                'updated_at':item['created'],'history':[{'status':item['status'],'at':item['created'],'actor_id':actor['id']}]}
        with _lock:
            if self.get(item['id']) is not None:raise FileExistsError('Ticket reference already exists')
            folder=self._folder(contact)
            self._write(folder/'customer.json',{'schema_version':1,'data_mode':self.mode,**contact})
            self._write(folder/(item['id']+'.json'),record)
        return record

    def update_status(self,reference,status,actor):
        return self.update_details(reference,{'status':status},actor)

    def update_details(self,reference,changes,actor):
        from fastapi import HTTPException
        with _lock:
            for path,record in self._records():
                if record['id']!=reference:continue
                expected=changes.get('expected_updated_at')
                if expected and expected!=record.get('updated_at'):
                    raise HTTPException(409,'This ticket was updated by another operator. Refresh the ticket before saving.')
                previous={k:record.get(k) for k in ('status','description','category','urgency','resolution')}
                updated={k:v for k,v in changes.items() if k in previous and v is not None}
                comment=changes.get('comment','').strip()
                if not comment and all(record.get(k)==v for k,v in updated.items()):return record
                record.update(updated)
                stamp=datetime.now(ZoneInfo('Asia/Kolkata')).isoformat()
                record['updated_at']=stamp
                record.setdefault('history',[]).append({'status':record['status'],'at':stamp,'actor_id':actor['id'],'actor_name':actor.get('name'),'action':'Ticket updated','comment':comment,'resolution':record.get('resolution',''),'changes':updated,'previous':previous})
                self._write(path,record)
                return record
        return None

    def record_action(self,reference,actor,action,details,previous):
        with _lock:
            for path,record in self._records():
                if record['id']!=reference:continue
                stamp=datetime.now(ZoneInfo('Asia/Kolkata')).isoformat()
                record['updated_at']=stamp
                record.setdefault('history',[]).append({'status':record['status'],'at':stamp,'actor_id':actor['id'],'action':action,'details':details,'previous':previous})
                self._write(path,record)
                return record
            raise ValueError('Ticket not found')

    def remove_validation_records(self,user_ids):
        """Only the automated validation runner uses this cleanup path."""
        if not all(uid.startswith('validation-') for uid in user_ids):raise ValueError('Validation identities required')
        with _lock:
            folders=set()
            for path,record in list(self._records()):
                if record['user_id'] in user_ids or record.get('submitted_by',{}).get('user_id') in user_ids:
                    path.unlink();folders.add(path.parent)
            for folder in folders:
                if not list(folder.glob('UC-*.json')):
                    profile=folder/'customer.json'
                    if profile.exists():
                        contact=json.loads(profile.read_text(encoding='utf-8'))
                        if contact.get('user_id') in user_ids:profile.unlink()
                    if not any(folder.iterdir()):folder.rmdir()


def ticket_store():return FileTicketStore()
