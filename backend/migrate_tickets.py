"""Export existing SQLite tickets once; existing filesystem records are never overwritten."""
from backend.app.main import app  # loads local configuration
from backend.app.security import db
from backend.app.ticket_store import ticket_store

def migrate():
    store=ticket_store()
    with db() as c:
        if not c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='tickets'").fetchone():return 0
        rows=[dict(r) for r in c.execute('SELECT * FROM tickets ORDER BY created')]
        users={r['id']:dict(r) for r in c.execute('SELECT id,name,email,phone,role FROM users')}
    imported=0
    for row in rows:
        if store.get(row['id']) is not None:continue
        actor=users.get(row['user_id'],{'id':row['user_id'],'role':'consumer'})
        consumer=actor if actor['role']=='consumer' else {}
        customer={'user_id':consumer.get('id'),'name':consumer.get('name'),'email':consumer.get('email'),
                  'phone':consumer.get('phone'),'meter':row['meter'],'account':None}
        store.create(row,customer,actor)
        imported+=1
    return imported

if __name__=='__main__':print('Legacy tickets exported:',migrate(),'(original SQLite records retained)')
