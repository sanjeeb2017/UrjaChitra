import csv
import re
from datetime import timedelta
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app, today
from backend.app import queries
from backend.app.analytics import seasonal_forecast, forecast_metrics, detect_signals


@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setenv('APP_DATABASE',str(tmp_path/'test.sqlite3'))
    monkeypatch.setenv('TICKET_DIRECTORY',str(tmp_path/'ticket'))
    monkeypatch.setenv('BILLING_DETAILS_DIRECTORY',str(tmp_path/'billing'))
    monkeypatch.setenv('DATA_MODE','demo')
    with TestClient(app) as c:yield c

def login(client,role='consumer'):
    response=client.post('/api/auth/login',json={'identity':role+'@demo.urja','password':'Demo@12345','role':role})
    assert response.status_code==200,response.text
    client.headers['X-CSRF-Token']=response.json()['csrf']
    return response.json()

def test_auth_scope_and_csrf(client):
    assert client.get('/api/consumer/dashboard').status_code==401
    login(client)
    assert client.get('/api/operator/overview').status_code==403
    assert client.get('/api/consumer/dashboard?meter=MTR-1043').status_code==403
    assert client.get('/api/consumer/dashboard?meter=%27%20OR%201%3D1').status_code==403
    client.headers.pop('X-CSRF-Token')
    assert client.post('/api/auth/logout').status_code==403

def test_dashboard_and_validation(client):
    login(client)
    data=client.get('/api/consumer/dashboard').json()
    assert len(data['intervals'])==96
    assert data['summary']['today_kwh']==round(sum(r['kwh_import'] for r in data['intervals']),2)
    assert len(data['forecast'])==96
    assert data['mode']=='demo'
    assert client.get('/api/consumer/consumption?start=2026-01-01&end=2026-12-01').status_code==422
    assert client.get('/api/consumer/consumption?start=2026-12-09&end=2026-01-01').status_code==422
    assert client.get('/api/consumer/bills').status_code==200
    assert client.get('/api/consumer/anomalies').status_code==200

def test_ticket_lifecycle_and_alert_persistence(client):
    login(client)
    response=client.post('/api/tickets',json={'category':'Billing','description':'Please explain my latest energy bill.','urgency':'Normal'})
    assert response.status_code==201
    ref=response.json()['id']
    assert client.get('/api/tickets/'+ref).json()['status']=='Open'
    assert client.patch('/api/tickets/'+ref,json={'status':'Resolved'}).status_code==403
    alert=client.get('/api/consumer/dashboard').json()['alerts'][0]['id']
    assert client.patch('/api/alerts/'+alert,json={'status':'Acknowledged'}).status_code==200
    assert client.get('/api/consumer/dashboard').json()['alerts'][0]['status']=='Acknowledged'
    login(client,'operator')
    assert client.patch('/api/tickets/'+ref,json={'status':'Resolved'}).status_code==200
    assert client.get('/api/tickets').json()[0]['status']=='Resolved'
    assert client.get('/api/tickets/'+ref).json()['history'][-1]['status']=='Resolved'
    assert client.get('/api/operator/overview').json()['counts']['consumers']==8

def test_ticket_files_include_customer_and_survive_reopening(client):
    import json
    from backend.app.ticket_store import ticket_store
    from backend.app.security import db
    user=login(client)
    payload={'category':'Meter issue','description':'The meter display needs to be checked.','urgency':'High'}
    response=client.post('/api/tickets',json=payload)
    assert response.status_code==201
    ref=response.json()['id']
    root=ticket_store().root
    paths=list(root.glob('customer-*/'+ref+'.json'))
    assert len(paths)==1
    saved=json.loads(paths[0].read_text(encoding='utf-8'))
    contact=json.loads((paths[0].parent/'customer.json').read_text(encoding='utf-8'))
    assert saved['description']==payload['description']
    assert contact['name']=='Aarav Sharma' and contact['email']=='consumer@demo.urja'
    assert contact['meter']=='MTR-1042'
    assert not {'password','csrf','token'} & contact.keys()
    assert ticket_store().get(ref)['status']=='Open'
    with db() as c:assert c.execute('SELECT COUNT(*) FROM tickets').fetchone()[0]==0
    login(client,'operator')
    assert client.patch('/api/tickets/'+ref,json={'status':'In progress'}).status_code==200
    changed=json.loads(paths[0].read_text(encoding='utf-8'))
    assert changed['status']=='In progress'
    assert [h['status'] for h in changed['history']]==['Open','In progress']
    assert changed['user_id']==user['id']

def test_file_tickets_are_customer_scoped_and_fail_without_false_success(client,monkeypatch):
    from backend.app.ticket_store import FileTicketStore,ticket_store
    login(client)
    payload={'category':'Billing','description':'Please review my billing period.','urgency':'Normal'}
    created=client.post('/api/tickets',json=payload)
    assert created.status_code==201
    reg=client.post('/api/auth/register',json={'name':'Another Consumer','email':'other@example.com','phone':'9876543299','password':'StrongPass123','confirmation':'StrongPass123','consent':True}).json()
    client.headers['X-CSRF-Token']=reg['csrf']
    assert client.get('/api/tickets').json()==[]
    assert client.get('/api/tickets/'+created.json()['id']).status_code==404
    def fail_write(self,path,data):raise OSError('Simulated unavailable storage')
    monkeypatch.setattr(FileTicketStore,'_write',fail_write)
    assert client.post('/api/tickets',json=payload).status_code==503
    assert client.get('/api/tickets').json()==[]

def test_legacy_ticket_export_is_idempotent(client):
    from backend.app.security import db
    from backend.app.ticket_store import ticket_store
    from backend.migrate_tickets import migrate
    with db() as c:
        c.execute('INSERT INTO tickets VALUES(?,?,?,?,?,?,?,?)',('UC-1234ABCD','consumer','MTR-1042','Billing','Legacy support ticket','Normal','Open','2026-09-30T12:00:00+05:30'))
    assert migrate()==1
    ticket_store().update_status('UC-1234ABCD','Resolved',{'id':'operator'})
    assert migrate()==0
    assert ticket_store().get('UC-1234ABCD')['status']=='Resolved'

def test_ticket_paths_cannot_traverse_outside_root(client):
    from backend.app.ticket_store import ticket_store
    store=ticket_store()
    customer={'user_id':'../../outside','meter':'../outside/meter','name':'Example'}
    item={'id':'UC-1234FFFF','user_id':customer['user_id'],'meter':customer['meter'],'category':'Other','description':'Example record for path checks','urgency':'Normal','status':'Open','created':'2026-09-30T00:00:00+05:30'}
    store.create(item,customer,{'id':'actor','role':'operator'})
    paths=list(store.root.glob('customer-*/*.json'))
    assert len(paths)==2
    assert all(path.resolve().is_relative_to(store.root) for path in paths)
    assert store.update_status('../../outside','Resolved',{'id':'actor'}) is None

def test_registration_does_not_grant_roles(client):
    fields={'name':'Test Consumer','email':'test@example.com','phone':'9876543210','password':'StrongPass123','confirmation':'StrongPass123','consent':True,'account':'MTR-1047','role':'operator'}
    result=client.post('/api/auth/register',json=fields)
    assert result.status_code==201
    assert result.json()['role']=='consumer'
    assert result.json()['meter']=='MTR-1042'
    assert 'password' not in result.json()
    assert client.post('/api/auth/register',json=fields).status_code==409
    fields['email']='invalid'
    assert client.post('/api/auth/register',json=fields).status_code==422

def test_assistant_grounding_and_confirmation(client):
    login(client)
    assert '₹' in client.post('/api/assistant',json={'message':'Show my latest bill'}).json()['reply']
    assert client.post('/api/assistant',json={'message':'Log a ticket'}).json()['action']=='ticket'
    assert client.get('/api/tickets').json()==[]
    assert client.post('/api/assistant',json={'message':'Show my latest bill','meter':'MTR-1044'}).status_code==403

def test_assistant_handles_withheld_bill_amount(client,monkeypatch):
    from backend.app.data import Demo
    login(client)
    monkeypatch.setattr(Demo,'bills',lambda self,account:[{'posting_month':202611,'net_billed_amount':None,'net_units_kwh':None}])
    response=client.post('/api/assistant',json={'message':'Show my latest bill'})
    assert response.status_code==200
    assert 'no bill amount available' in response.json()['reply']
    assert 'not a zero-value bill' in response.json()['reply']

def test_login_rate_limit_and_origin(client):
    for _ in range(10):assert client.post('/api/auth/login',json={'identity':'nobody@example.com','password':'bad','role':'consumer'}).status_code==401
    assert client.post('/api/auth/login',json={'identity':'nobody@example.com','password':'bad','role':'consumer'}).status_code==429
    assert client.post('/api/auth/forgot',headers={'Origin':'https://malicious.example'}).status_code==403

def test_live_registration_requires_meter_verification(client,monkeypatch):
    monkeypatch.setenv('DATA_MODE','databricks')
    data={'name':'New User','email':'new@example.com','phone':'9876543211','password':'StrongPass123','confirmation':'StrongPass123','consent':True,'account':'MTR-1047'}
    response=client.post('/api/auth/register',json=data)
    assert response.json()['meter'] is None
    client.headers['X-CSRF-Token']=response.json()['csrf']
    assert client.get('/api/consumer/dashboard').status_code==409
    assert client.post('/api/auth/login',json={'identity':'operator@demo.urja','password':'Demo@12345','role':'operator'}).status_code==403

def test_demo_registered_session_cannot_enter_live_mode(client,monkeypatch):
    data={'name':'Demo User','email':'demo-new@example.com','phone':'9876543215','password':'StrongPass123','confirmation':'StrongPass123','consent':True}
    response=client.post('/api/auth/register',json=data)
    assert response.status_code==201
    monkeypatch.setenv('DATA_MODE','databricks')
    assert client.get('/api/consumer/dashboard').status_code==403

def test_queries_use_dictionary_identifiers():
    with open(Path(__file__).resolve().parents[2]/'hackathon_data_dictionary.csv',newline='',encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
    tables={r['table_name'] for r in rows}
    for name,sql in vars(queries).items():
        if not name.isupper():continue
        if sql=='SHOW TABLES':continue
        if name=='NETWORK_LOCATIONS':
            cols={r['column_name'] for r in rows if r['table_name']=='gold_dim_consumer'}
            assert {'division','sub_division','feeder_name','transformer_name'}<=cols
            continue
        if name=='NETWORK_DEMAND':
            assert sql.count('?')==7
            for alias,table in [('c','gold_meter_interval_consumption'),('d','gold_dim_consumer')]:
                cols={r['column_name'] for r in rows if r['table_name']==table}
                assert set(re.findall(r'\b'+alias+r'\.(\w+)',sql))<=cols
            continue
        if name=='NETWORK_OUTAGES':
            assert sql.count('?')==3
            for alias,table in [('o','gold_outage'),('d','gold_dim_consumer')]:
                cols={r['column_name'] for r in rows if r['table_name']==table}
                assert set(re.findall(r'\b'+alias+r'\.(\w+)',sql))<=cols
            continue
        if name=='AREA_OUTAGES':
            assert sql.count('?')==4
            for alias,table in [('o','gold_outage'),('d','gold_dim_consumer'),('target','gold_dim_consumer')]:
                cols={r['column_name'] for r in rows if r['table_name']==table}
                assert set(re.findall(r'\b'+alias+r'\.(\w+)',sql))<=cols
            assert 'd.division <=> target.division' in sql
            continue
        if name=='LOCATION_DEMAND':
            assert sql.count('?')==2
            assert 'gold_meter_interval_consumption' in tables and 'gold_dim_consumer' in tables
            source=sql.split('), slots')[0]
            for alias,table in [('c','gold_meter_interval_consumption'),('d','gold_dim_consumer')]:
                cols={r['column_name'] for r in rows if r['table_name']==table}
                assert set(re.findall(r'\b'+alias+r'\.(\w+)',source))<=cols
            continue
        table=re.search(r'FROM (\w+)',sql).group(1)
        assert table in tables
        columns={r['column_name'] for r in rows if r['table_name']==table}
        selected=sql.split('SELECT ')[1].split(' FROM')[0]
        assert selected=='*' or all(re.sub(r'^MAX\((\w+)\) AS \w+$',r'\1',c.strip()) in columns for c in selected.split(','))
        assert ';' not in sql

def test_analytics_missing_targets_and_thresholds():
    target=today()
    historical=[{'interval_start_ts':str(target-timedelta(days=28))+'T00:00:00','kwh_import':.25}]
    assert seasonal_forecast(historical,[str(target)+'T00:00:00'])[0]['forecast_kwh']==.25
    assert seasonal_forecast([],[str(target)+'T00:00:00'])[0]['forecast_kwh'] is None
    metrics=forecast_metrics([1,2,None,0],[2,2,99,0])
    assert metrics['n']==3 and metrics['mae']==pytest.approx(1/3)
    assert forecast_metrics([0],[0])['mape'] is None
    signals=detect_signals([{'interval_start_ts':'2026-01-01T00:00:00','kwh_import':.1,'v_r':270}])
    assert {s['type'] for s in signals}=={'Missing readings','Voltage irregularity'}

def test_location_demand_access_and_grouping(client):
    login(client)
    assert client.get('/api/operator/location-demand').status_code==403
    login(client,'operator')
    response=client.get('/api/operator/location-demand?group_by=feeder')
    assert response.status_code==200
    rows=response.json()['locations']
    assert len(rows)==3
    assert sum(r['reporting_meters'] for r in rows)==8
    assert all(r['observed_slots']==96 for r in rows)
    division=client.get('/api/operator/location-demand?group_by=division').json()['locations']
    assert len(division)==1
    assert division[0]['energy_kwh']==pytest.approx(sum(r['energy_kwh'] for r in rows))
    assert client.get('/api/operator/location-demand?group_by=division%27').status_code==422

def test_location_peak_is_coincident(monkeypatch):
    from backend.app.data import Demo
    demo=Demo()
    monkeypatch.setattr(demo,'consumers',lambda:[{'meter_code':m,'division':'One'} for m in ('a','b')])
    monkeypatch.setattr(demo,'intervals',lambda m,start,end:[{'interval_start_ts':'2026-09-30T00:00:00','kwh_import':1 if m=='a' else 0},{'interval_start_ts':'2026-09-30T00:15:00','kwh_import':0 if m=='a' else 2}])
    result=demo.location_demand('division',today())[0]
    assert result['peak_kw']==8 # not 4 + 8: meter peaks occur at different times
    assert result['energy_kwh']==3
    assert result['reporting_meters']==2


def test_monthly_bill_pdf_and_contact_scope(client):
    from io import BytesIO
    from pypdf import PdfReader
    assert client.get('/api/consumer/bills/202601/download').status_code==401
    login(client)
    assert client.get('/api/consumer/billing-details').json()['name']=='Aarav Sharma'
    contact={'name':'Sample Customer','address':'42 Sample Street\nTest City 123456'}
    assert client.put('/api/consumer/billing-details',json=contact).status_code==200
    assert client.get('/api/consumer/billing-details').json()['address']==contact['address']
    bills=client.get('/api/consumer/bills').json()
    latest=str(max(b['posting_month'] for b in bills))
    assert client.get('/api/consumer/bills/'+latest+'/download').status_code==409
    month=str(bills[1]['posting_month'])
    response=client.get('/api/consumer/bills/'+month+'/download')
    assert response.status_code==200,response.text if response.status_code!=200 else ''
    assert response.headers['content-type']=='application/pdf'
    assert month in response.headers['content-disposition']
    pdf=PdfReader(BytesIO(response.content))
    text=' '.join(page.extract_text() for page in pdf.pages)
    assert 'Sample Customer' in text and '42 Sample Street' in text
    assert 'MTR-1042' in text and 'BILLED ENERGY' in text
    from backend.app.billing import formatted
    assert formatted(bills[1]['net_billed_amount']) in text
    assert formatted(bills[1]['net_units_kwh']) in text
    from backend.app.billing import period_label
    assert period_label(month) in text
    assert period_label(latest) not in text
    assert 'Recent billed usage' not in text
    assert len(pdf.pages)==1
    assert client.get('/api/consumer/bills/'+month+'/download?meter=MTR-1043').status_code==403
    assert client.get('/api/consumer/billing-details?meter=MTR-1043').status_code==403
    assert client.get('/api/consumer/bills/202613/download').status_code==422
    assert client.get('/api/consumer/bills/190001/download').status_code==404
    client.headers.pop('X-CSRF-Token')
    assert client.put('/api/consumer/billing-details',json=contact).status_code==403
    login(client,'operator')
    assert client.get('/api/consumer/billing-details?meter=MTR-1042').json()['name']=='Sample Customer'
    response=client.get('/api/consumer/bills/'+month+'/download?meter=MTR-1042')
    assert response.status_code==200
    assert 'Sample Customer' in ' '.join(p.extract_text() for p in PdfReader(BytesIO(response.content)).pages)


def test_pdf_unavailable_values():
    from backend.app.billing import bill_pdf
    from io import BytesIO
    from pypdf import PdfReader
    bill={'posting_month':202611,'net_units_kwh':None,'net_billed_amount':None}
    result=bill_pdf({'contract_account_code':'TEST','meter_code':'TEST'},bill,{'name':'Test Customer','address':''},[bill])
    text=' '.join(p.extract_text() for p in PdfReader(BytesIO(result)).pages)
    assert 'Address not provided' in text and 'Not available' in text
    assert 'INR 0.00' not in text


def test_budget_persistence_validation_and_ownership(client):
    assert client.get('/api/consumer/budget').status_code==401
    login(client)
    assert client.get('/api/consumer/budget').json()['amount'] is None
    for amount in [0,-1,10000001]:
        assert client.put('/api/consumer/budget',json={'amount':amount}).status_code==422
    assert client.put('/api/consumer/budget',json={'amount':2500.50}).json()['amount']==2500.50
    assert client.get('/api/consumer/budget').json()['amount']==2500.50
    client.headers.pop('X-CSRF-Token')
    assert client.put('/api/consumer/budget',json={'amount':1}).status_code==403
    response=client.post('/api/auth/register',json={'name':'Other Customer','email':'budget-other@example.com','phone':'9876543233','password':'StrongPass123','confirmation':'StrongPass123','consent':True})
    client.headers['X-CSRF-Token']=response.json()['csrf']
    assert client.get('/api/consumer/budget').json()['amount'] is None
    login(client)
    assert client.get('/api/consumer/budget').json()['amount']==2500.50
    assert client.delete('/api/consumer/budget').json()['amount'] is None
    login(client,'operator')
    assert client.put('/api/consumer/budget',json={'amount':1}).status_code in (403,409)


def test_area_outages_scope_and_status(client,monkeypatch):
    from backend.app.data import Demo
    from datetime import datetime
    from zoneinfo import ZoneInfo
    assert client.get('/api/consumer/area-outages').status_code==401
    login(client)
    assert client.get('/api/consumer/area-outages?meter=MTR-1043').status_code==403
    assert client.get('/api/consumer/area-outages').json()['status']=='no_recent_reports'
    now=datetime.now(ZoneInfo('Asia/Kolkata')).replace(tzinfo=None)
    def reports(self,meter,checked,since):
        assert meter=='MTR-1042' and (checked-since).total_seconds()==86400
        return [{'outage_start_ts':(now-timedelta(hours=2)).isoformat(),'restoration_ts':None,'outage_minutes':None}]
    monkeypatch.setattr(Demo,'area_outages',reports)
    result=client.get('/api/consumer/area-outages').json()
    assert result['status']=='restoration_unconfirmed' and result['unconfirmed_count']==1
    assert 'meter_code' not in result and 'reports' not in result
    monkeypatch.setattr(Demo,'area_outages',lambda *args:[{'outage_start_ts':(now-timedelta(hours=2)).isoformat(),'restoration_ts':(now-timedelta(hours=1)).isoformat(),'outage_minutes':60}])
    assert client.get('/api/consumer/area-outages').json()['status']=='restored'


def test_scheduled_outage_lifecycle_and_validation(client):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    now=datetime.now(ZoneInfo('Asia/Kolkata'))
    payload={'meter':'MTR-1042','scope':'meter','start':(now+timedelta(days=1)).isoformat(),'end':(now+timedelta(days=1,hours=2)).isoformat(),'reason':'Scheduled maintenance validation'}
    login(client)
    assert client.post('/api/operator/planned-outages',json=payload).status_code==403
    login(client,'operator')
    assert client.post('/api/operator/planned-outages',json={**payload,'end':payload['start']}).status_code==422
    assert client.post('/api/operator/planned-outages',json={**payload,'start':(now-timedelta(hours=1)).isoformat()}).status_code==422
    assert client.post('/api/operator/planned-outages',json={**payload,'start':(now+timedelta(days=1)).replace(tzinfo=None).isoformat()}).status_code==422
    result=client.post('/api/operator/planned-outages',json=payload)
    assert result.status_code==201
    reference=result.json()['id']
    assert client.get('/api/consumer/area-outages?meter=MTR-1043').json()['planned']==[]
    login(client)
    notice=client.get('/api/consumer/area-outages').json()['planned'][0]
    assert notice['id']==reference and notice['reason']==payload['reason']
    assert notice['start'].endswith('+05:30')
    assert 'meter' not in notice
    assert client.delete('/api/operator/planned-outages/'+reference).status_code==403
    login(client,'operator')
    assert client.delete('/api/operator/planned-outages/'+reference).status_code==200
    assert client.get('/api/consumer/area-outages?meter=MTR-1042').json()['planned']==[]
    client.headers.pop('X-CSRF-Token')
    assert client.post('/api/operator/planned-outages',json=payload).status_code==403


def test_schedule_feeder_scope_and_expiry(client,monkeypatch):
    from backend.app.data import Demo
    from backend.app.security import db
    from datetime import datetime
    from zoneinfo import ZoneInfo
    import json
    now=datetime.now(ZoneInfo('Asia/Kolkata'))
    profile=Demo.profile
    def scoped(self,meter):
        result=profile(self,meter)
        if result:result.update(feeder_name='Test feeder',division='D',sub_division='S' if meter in ('MTR-1042','MTR-1043') else 'Other')
        return result
    monkeypatch.setattr(Demo,'profile',scoped)
    login(client,'operator')
    payload={'meter':'MTR-1042','scope':'feeder','start':(now+timedelta(days=1)).isoformat(),'end':(now+timedelta(days=1,hours=2)).isoformat(),'reason':'Scheduled feeder maintenance'}
    result=client.post('/api/operator/planned-outages',json=payload).json()
    assert len(client.get('/api/consumer/area-outages?meter=MTR-1043').json()['planned'])==1
    assert client.get('/api/consumer/area-outages?meter=MTR-1044').json()['planned']==[]
    result['end']=(now-timedelta(seconds=1)).isoformat()
    with db() as c:c.execute('UPDATE planned_outages SET payload=? WHERE id=?',(json.dumps(result),result['id']))
    assert client.get('/api/consumer/area-outages?meter=MTR-1042').json()['planned']==[]


def test_consumer_profile_edit_validation_and_login(client):
    assert client.get('/api/consumer/details').status_code==401
    login(client)
    original=client.get('/api/consumer/details').json()
    assert original['name']=='Aarav Sharma' and original['phone']=='9000000001'
    payload={'name':'Updated Customer','email':'updated@example.com','phone':'9876543222','address':'42 Sample Road\nSample City 123456'}
    assert client.put('/api/consumer/details',json={**payload,'meter':'MTR-1043'}).status_code==422
    for field,value in [('name','  '),('email','invalid'),('phone','abcd')]:
        assert client.put('/api/consumer/details',json={**payload,field:value}).status_code==422
    assert client.put('/api/consumer/details',json={**payload,'email':'operator@demo.urja'}).status_code==409
    assert client.get('/api/consumer/details').json()['name']==original['name']
    response=client.put('/api/consumer/details',json=payload)
    assert response.status_code==200
    assert response.json()['meter']=='MTR-1042'
    assert client.get('/api/auth/me').json()['name']==payload['name']
    assert client.get('/api/consumer/billing-details').json()['address']==payload['address']
    assert client.get('/api/consumer/billing-details').json()['name']==payload['name']
    client.headers.pop('X-CSRF-Token')
    assert client.put('/api/consumer/details',json=payload).status_code==403
    for identity in (payload['email'],payload['phone']):
        assert client.post('/api/auth/login',json={'identity':identity,'password':'Demo@12345','role':'consumer'}).status_code==200
    login(client,'operator')
    assert client.get('/api/consumer/details').status_code==403
    assert client.put('/api/consumer/details',json=payload).status_code==403


def test_profile_edit_does_not_change_other_consumers(client):
    from backend.app.security import db
    login(client)
    response=client.post('/api/auth/register',json={'name':'Other Profile','email':'other-profile@example.com','phone':'9876543219','password':'StrongPass123','confirmation':'StrongPass123','consent':True})
    client.headers['X-CSRF-Token']=response.json()['csrf']
    assert client.put('/api/consumer/details',json={'name':'Other Updated','email':'other-updated@example.com','phone':'9876543218','address':'Other address'}).status_code==200
    with db() as c:assert c.execute("SELECT name FROM users WHERE id='consumer'").fetchone()['name']=='Aarav Sharma'


def test_operator_outage_notice_board(client,monkeypatch):
    from backend.app.data import Demo
    from datetime import datetime
    from zoneinfo import ZoneInfo
    now=datetime.now(ZoneInfo('Asia/Kolkata')).replace(tzinfo=None)
    login(client)
    assert client.get('/api/operator/outage-notices').status_code==403
    login(client,'operator')
    rows=[{'division':'East','section':'Central','sub_division':'Zone','feeder_name':'F','transformer_name':'T','outage_start_ts':(now-timedelta(hours=1)).isoformat(),'restoration_ts':None}]*2
    monkeypatch.setattr(Demo,'network_outages',lambda *args:rows)
    data=client.get('/api/operator/outage-notices').json()
    assert data['recent_available'] is True and data['recent'][0]['count']==2
    assert data['recent'][0]['unconfirmed']==2 and len(data['recent'])==1
    future=datetime.now(ZoneInfo('Asia/Kolkata'))+timedelta(days=1)
    notice={'meter':'MTR-1042','scope':'division','start':future.isoformat(),'end':(future+timedelta(hours=1)).isoformat(),'reason':'Division maintenance preview'}
    assert client.post('/api/operator/planned-outages',json=notice).status_code==201
    assert client.get('/api/consumer/area-outages?meter=MTR-1042').json()['planned'][0]['scope']=='division'
    def failed(*args):raise RuntimeError('Warehouse unavailable')
    monkeypatch.setattr(Demo,'network_outages',failed)
    data=client.get('/api/operator/outage-notices').json()
    assert data['recent_available'] is False and len(data['planned'])==1


def test_network_demand_filters(client):
    login(client)
    assert client.get('/api/operator/network-demand').status_code==403
    login(client,'operator')
    result=client.get('/api/operator/network-demand').json()
    assert len(result['intervals'])==96
    assert all(r['division']=='Pune Urban' and r['sub_division']=='West' for r in result['locations'])
    selected=client.get('/api/operator/network-demand',params={'division':'Pune Urban','sub_division':'West'}).json()
    assert selected['intervals']==result['intervals']
    assert client.get('/api/operator/network-demand',params={'division':'Unknown'}).json()['intervals']==[]
    assert client.get('/api/operator/network-demand',params={'division':'Pune Urban','sub_division':'Unknown'}).json()['intervals']==[]
    assert client.get('/api/operator/network-demand?sub_division=West').status_code==422


def test_location_publisher_audience_and_validation(client,monkeypatch):
    from backend.app.data import Demo
    from backend.app.main import planned_notices
    locations=[dict(division='East',sub_division='Central',feeder_name='Shared',transformer_name='T1'),
               dict(division='West',sub_division='Central',feeder_name='Shared',transformer_name='T1'),
               dict(division='East',sub_division='North',feeder_name='Other',transformer_name='T2')]
    monkeypatch.setattr(Demo,'network_locations',lambda self:locations)
    login(client,'operator')
    from datetime import datetime
    from zoneinfo import ZoneInfo
    start=datetime.now(ZoneInfo('Asia/Kolkata'))+timedelta(days=1)
    body=dict(start=start.isoformat(),end=(start+timedelta(hours=1)).isoformat(),reason='Scheduled maintenance',scope='network')
    for filters,expected in [({},[True,True,True]),({'division':'East'},[True,False,True]),({'division':'East','sub_division':'Central'},[True,False,False]),({'division':'East','feeder_name':'Shared','transformer_name':'T1'},[True,False,False])]:
        created=client.post('/api/operator/planned-outages',json={**body,**filters})
        assert created.status_code==201,created.text
        reference=created.json()['id']
        for loc,matches in zip(locations,expected):
            assert any(r['id']==reference for r in planned_notices({**loc,'meter_code':'sample'}))==matches
        assert client.delete('/api/operator/planned-outages/'+reference).status_code==200
    assert client.post('/api/operator/planned-outages',json={**body,'division':'West','feeder_name':'Other'}).status_code==422
    login(client)
    assert client.post('/api/operator/planned-outages',json=body).status_code==403


def test_operator_billing_correction_and_assistant_cases(client):
    login(client)
    created=client.post('/api/tickets',json={'category':'Billing','description':'Please correct my billing name and address','urgency':'Normal'}).json()
    payload={'ticket':created['id'],'name':'Updated Customer','address':'12 Main Road, Pune, Maharashtra 411001'}
    path='/api/operator/consumers/MTR-1042/billing-details'
    assert client.put(path,json=payload).status_code==403
    login(client,'operator')
    assert client.put(path,json={**payload,'address':'bad'}).status_code==422
    assert client.put('/api/operator/consumers/MTR-1043/billing-details',json=payload).status_code==422
    assert client.put(path,json=payload).status_code==200
    record=client.get('/api/tickets/'+created['id']).json()
    assert record['history'][-1]['action']=='Billing contact updated'
    assert record['history'][-1]['actor_id']=='operator'
    answer=client.post('/api/assistant',json={'meter':'MTR-1042','message':'Show consumer case history'}).json()
    assert created['id'] in answer['reply']
    assert 'daily average' in client.post('/api/assistant',json={'meter':'MTR-1042','message':'Show usage statistics'}).json()['reply']
    client.patch('/api/tickets/'+created['id'],json={'status':'Resolved'})
    assert client.put(path,json=payload).status_code==422
    login(client)
    assert client.get('/api/consumer/billing-details').json()['address']==payload['address']


def test_network_feeder_selection(client):
    login(client,'operator')
    data=client.get('/api/operator/network-demand',params={'division':'Pune Urban','sub_division':'West','feeder_name':'Baner North'}).json()
    assert len(data['intervals'])==96
    assert all(r['reporting_meters']==3 for r in data['intervals'])
    assert client.get('/api/operator/network-demand',params={'feeder_name':'Missing'}).json()['intervals']==[]


def test_ticket_comments_resolution_and_conflict(client):
    login(client)
    ticket=client.post('/api/tickets',json={'category':'Billing','description':'Please check my latest statement','urgency':'Normal'}).json()
    path='/api/tickets/'+ticket['id']
    assert client.patch(path,json={'comment':'Customer cannot edit operator notes'}).status_code==403
    login(client,'operator')
    payload={'status':'In progress','description':'Investigate the latest billing statement','urgency':'High','category':'Billing','comment':'Called the consumer and checked the readings.','resolution':'Verified interval totals against the statement.','expected_updated_at':ticket['updated_at']}
    result=client.patch(path,json=payload)
    assert result.status_code==200,result.text
    record=result.json()
    assert record['history'][-1]['comment']==payload['comment']
    assert record['resolution']==payload['resolution']
    assert record['urgency']=='High'
    assert client.patch(path,json=payload).status_code==409
    assert client.patch(path,json={'status':'Resolved','comment':'Consumer confirmed the explanation.'}).status_code==200
    login(client)
    record=client.get(path).json()
    assert record['status']=='Resolved' and record['history'][-1]['comment']=='Consumer confirmed the explanation.'
    assert record['history'][-2]['actor_id']=='operator'


def test_consumer_edit_creates_tracking_ticket(client):
    login(client)
    path='/api/operator/consumers/MTR-1042/details'
    details=dict(name='Updated Customer',email='updated@example.com',phone='9000000003',address='12 New Road, Pune 411001',method='Phone')
    assert client.put(path,json=details).status_code==403
    login(client,'operator')
    assert client.put(path,json={**details,'email':'invalid'}).status_code==422
    assert client.put(path,json={**details,'phone':'123'}).status_code==422
    assert client.put(path,json={**details,'method':'SMS'}).status_code==422
    result=client.put(path,json=details)
    assert result.status_code==200,result.text
    ticket=client.get('/api/tickets/'+result.json()['ticket']).json()
    assert ticket['meter']=='MTR-1042' and ticket['method']=='Phone'
    assert ticket['status']=='Resolved' and ticket['submitted_by']['user_id']=='operator'
    assert ticket['profile_update']['updated']['email']==details['email']
    assert client.get(path).json()['name']==details['name']
    assert client.get('/api/consumer/billing-details?meter=MTR-1042').json()['address']==details['address']
    assert client.put('/api/operator/consumers/MTR-1043/details',json={**details,'email':'source@example.com','method':'Email'}).status_code==200
    assert client.get('/api/operator/consumers/MTR-1043/details').json()['email']=='source@example.com'
    client.post('/api/auth/logout')
    assert client.post('/api/auth/login',json={'identity':details['email'],'password':'Demo@12345','role':'consumer'}).status_code==200
    assert any(t['id']==ticket['id'] for t in client.get('/api/tickets').json())


def test_bijili_account_from_question(client):
    login(client,'operator')
    response=client.post('/api/assistant',json={'message':'Show latest bill for UC-2048-7310'})
    assert response.status_code==200
    assert 'latest available bill' in response.json()['reply']


def test_operator_own_profile_edit(client):
    body={'name':'Updated Operator','email':'updated.operator@example.com','phone':'9000000055'}
    assert client.get('/api/operator/details').status_code==401
    login(client)
    assert client.get('/api/operator/details').status_code==403
    assert client.put('/api/operator/details',json=body).status_code==403
    login(client,'operator')
    assert client.get('/api/operator/details').json()['phone']=='9000000002'
    assert client.put('/api/operator/details',json={**body,'email':'invalid'}).status_code==422
    assert client.put('/api/operator/details',json={**body,'phone':'123'}).status_code==422
    assert client.put('/api/operator/details',json={**body,'role':'admin'}).status_code==422
    assert client.put('/api/operator/details',json={**body,'email':'consumer@demo.urja'}).status_code==409
    result=client.put('/api/operator/details',json=body)
    assert result.status_code==200,result.text
    assert result.json()['role']=='operator' and result.json()['id']=='operator'
    assert client.get('/api/auth/me').json()['name']==body['name']
    assert client.get('/api/operator/details').json()['phone']==body['phone']
    client.headers.pop('X-CSRF-Token')
    assert client.put('/api/operator/details',json=body).status_code==403
    assert client.post('/api/auth/login',json={'identity':body['email'],'password':'Demo@12345','role':'operator'}).status_code==200


def test_operator_performance_access_and_updates(client):
    assert client.get('/api/operator/performance').status_code==401
    login(client)
    assert client.get('/api/operator/performance').status_code==403
    ticket=client.post('/api/tickets',json={'category':'Billing','description':'Please check this billing amount','urgency':'High'}).json()
    login(client,'operator')
    report=client.get('/api/operator/performance').json()
    assert report['summary']['unassigned']==1
    assert all(set(row).isdisjoint({'password','csrf','phone'}) for row in report['operators'])
    client.patch('/api/tickets/'+ticket['id'],json={'status':'In progress','comment':'Reviewing the bill.'})
    report=client.get('/api/operator/performance').json()
    own=next(r for r in report['operators'] if r['id']=='operator')
    assert own['active']==1 and own['high_urgency']==1
    assert own['tickets'][0]['id']==ticket['id']
    assert report['summary']['unassigned']==0
    client.patch('/api/tickets/'+ticket['id'],json={'status':'Resolved','resolution':'Explained the billed units.'})
    own=next(r for r in client.get('/api/operator/performance').json()['operators'] if r['id']=='operator')
    assert own['active']==0 and own['resolved']==1 and own['worked']==1
