"""Operator workload derived from recorded ticket activity, not inferred staff assignments."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


def performance_report(operators,tickets,now=None):
    now=now or datetime.now(ZoneInfo('Asia/Kolkata'))
    def stamp(value):
        try:
            result=datetime.fromisoformat(str(value))
            return result if result.tzinfo else result.replace(tzinfo=ZoneInfo('Asia/Kolkata'))
        except (ValueError,TypeError):return None
    result={r['id']:{**r,'active':0,'in_progress':0,'open':0,'resolved':0,'worked':0,'updates_30d':0,'high_urgency':0,'profile_updates':0,'last_activity':None,'average_resolution_hours':None,'tickets':[],'recent_activity':[]} for r in operators}
    durations={key:[] for key in result}
    unassigned=[]
    support=[t for t in tickets if not t.get('profile_update')]
    for ticket in tickets:
        events=[h for h in ticket.get('history',[]) if h.get('actor_id') in result]
        if ticket.get('profile_update'):
            actor=ticket.get('submitted_by',{}).get('user_id')
            if actor in result:result[actor]['profile_updates']+=1
            continue
        touched={h['actor_id'] for h in events}
        last_actor=events[-1]['actor_id'] if events else None
        last_resolution=None
        previous_status=None
        for event in ticket.get('history',[]):
            if event.get('status')=='Resolved' and previous_status!='Resolved':last_resolution=event
            previous_status=event.get('status',previous_status)
        resolver=last_resolution.get('actor_id') if last_resolution and ticket['status']=='Resolved' else None
        created=stamp(ticket.get('created'))
        if ticket['status']!='Resolved':
            if last_actor:
                row=result[last_actor];row['active']+=1
                row['in_progress' if ticket['status']=='In progress' else 'open']+=1
                row['high_urgency']+=int(ticket.get('urgency')=='High')
            else:unassigned.append({'id':ticket['id'],'meter':ticket.get('meter'),'status':ticket['status'],'category':ticket.get('category'),'description':ticket.get('description')})
        if resolver in result:
            result[resolver]['resolved']+=1
            resolved_at=stamp(last_resolution.get('at'))
            if created and resolved_at and resolved_at>=created:durations[resolver].append((resolved_at-created).total_seconds()/3600)
        for actor in touched:
            row=result[actor];row['worked']+=1
            own=[e for e in events if e['actor_id']==actor]
            latest=max((stamp(e.get('at')) for e in own if stamp(e.get('at'))),default=None)
            if latest and (not row['last_activity'] or latest>stamp(row['last_activity'])):row['last_activity']=latest.isoformat()
            row['updates_30d']+=sum(bool(stamp(e.get('at')) and now-timedelta(days=30)<=stamp(e['at'])<=now) for e in own)
            row['tickets'].append({k:ticket.get(k) for k in ('id','meter','category','description','urgency','status','created','updated_at')})
            row['tickets'][-1].update(attribution='Active workload' if actor==last_actor and ticket['status']!='Resolved' else 'Resolved by operator' if actor==resolver else 'Previously worked',age_days=round(max(0,(now-created).total_seconds()/86400),1) if created and ticket['status']!='Resolved' else None)
            row['recent_activity'].extend({'ticket':ticket['id'],'at':e.get('at'),'status':e.get('status'),'action':e.get('action') or 'Ticket status recorded','comment':e.get('comment','')} for e in own)
    for actor,row in result.items():
        row['average_resolution_hours']=round(sum(durations[actor])/len(durations[actor]),1) if durations[actor] else None
        row['recent_activity']=sorted(row['recent_activity'],key=lambda e:stamp(e['at']) or datetime.min.replace(tzinfo=now.tzinfo),reverse=True)[:10]
        row['tickets'].sort(key=lambda t:t.get('updated_at') or t.get('created') or '',reverse=True)
    return {'checked_at':now.isoformat(),'operators':sorted(result.values(),key=lambda r:(-r['active'],r['name'].lower())),
            'unassigned':unassigned,'summary':{'operators':len(result),'support_tickets':len(support),'active':sum(t['status']!='Resolved' for t in support),'resolved':sum(t['status']=='Resolved' for t in support),'unassigned':len(unassigned)}}
