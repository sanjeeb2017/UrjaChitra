from datetime import datetime
from zoneinfo import ZoneInfo
from backend.app.operator_performance import performance_report


def test_workload_and_resolution_attribution():
    people=[dict(id='a',name='Alice',email='a@example.com'),dict(id='b',name='Bob',email='b@example.com'),dict(id='c',name='Cara',email='c@example.com')]
    def event(actor,status,at,**extra):return dict(actor_id=actor,status=status,at='2026-12-'+at+'+05:30',**extra)
    def ticket(id,status,history,**extra):return dict(id=id,status=status,history=history,created='2026-12-01T10:00:00+05:30',meter='M1',urgency='High',**extra)
    records=[ticket('active','In progress',[event('consumer','Open','01T10:00:00'),event('a','In progress','02T10:00:00'),event('b','In progress','03T10:00:00',comment='Taking over')]),
             ticket('closed','Resolved',[event('a','In progress','01T11:00:00'),event('a','Resolved','02T10:00:00'),event('b','Resolved','04T10:00:00',comment='Reviewed closure')]),
             ticket('unassigned','Open',[event('consumer','Open','01T10:00:00')]),
             ticket('profile','Resolved',[event('a','Resolved','05T10:00:00')],profile_update={'updated':{}},submitted_by={'user_id':'a'})]
    report=performance_report(people,records,datetime(2026,12,10,tzinfo=ZoneInfo('Asia/Kolkata')))
    rows={r['id']:r for r in report['operators']}
    assert report['summary']==dict(operators=3,support_tickets=3,active=2,resolved=1,unassigned=1)
    assert rows['a']['worked']==2 and rows['a']['active']==0 and rows['a']['resolved']==1
    assert rows['a']['average_resolution_hours']==24
    assert rows['a']['profile_updates']==1
    assert rows['b']['active']==1 and rows['b']['in_progress']==1 and rows['b']['high_urgency']==1
    assert rows['b']['resolved']==0 and rows['b']['worked']==2
    assert rows['b']['updates_30d']==2
    assert rows['c']['worked']==0 and rows['c']['average_resolution_hours'] is None
    assert report['unassigned'][0]['id']=='unassigned'
    records[1]['status']='In progress'
    records[1]['history'].append(event('b','In progress','06T10:00:00'))
    reopened=performance_report(people,records,datetime(2026,12,10,tzinfo=ZoneInfo('Asia/Kolkata')))
    rows={r['id']:r for r in reopened['operators']}
    assert rows['a']['resolved']==0 and rows['a']['average_resolution_hours'] is None
    assert rows['b']['active']==2
