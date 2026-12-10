import calendar
import math
import os
import time
from functools import lru_cache
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo
from . import queries


def scalar(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    return value


class JDBC:
    """One connection per request; secrets remain server-side; only prepared queries."""
    def query(self, sql, params=()):
        import jaydebeapi
        url = os.environ['DATABRICKS_JDBC_URL']
        warehouse = os.environ['DATABRICKS_WAREHOUSE_ID']
        props = {'httpPath': '/sql/1.0/warehouses/' + warehouse,
                 'ConnCatalog': os.getenv('DATABRICKS_CATALOG', 'hackathon'),
                 'ConnSchema': os.getenv('DATABRICKS_SCHEMA', 'gold')}
        if os.getenv('DATABRICKS_AUTH_TYPE','pat')=='oauth-m2m':
            # AuthMech in the URL must agree with the OAuth properties.
            import re
            url=re.sub(r'AuthMech=\d+', 'AuthMech=11', url, flags=re.IGNORECASE)
            props.update(AuthMech='11',Auth_Flow='1',OAuth2ClientId=os.environ['DATABRICKS_CLIENT_ID'],OAuth2Secret=os.environ['DATABRICKS_CLIENT_SECRET'])
        else:
            props.update(UID='token',PWD=os.environ['DATABRICKS_TOKEN'],AuthMech='3')
        conn = jaydebeapi.connect(os.getenv('DATABRICKS_JDBC_DRIVER', 'com.databricks.client.jdbc.Driver'),
                                 url, props, os.environ['DATABRICKS_JDBC_JAR'])
        try:
            cur = conn.cursor()
            try:
                cur.execute(sql, list(params))
                names = [c[0] for c in cur.description]
                return [dict(zip(names, map(scalar, row))) for row in cur.fetchall()]
            finally:
                cur.close()
        finally:
            conn.close()


class SQLConnector:
    """Native prepared parameters and renewable service-principal OAuth credentials."""
    def query(self, statement, params=()):
        from databricks.sql.exc import RequestError
        for attempt in range(2):
            try:return self._query(statement,params)
            except RequestError as exc:
                # Only read-only statements are used by this repository. A dropped
                # transport may be retried once; auth and SQL failures fail closed.
                transient=any(marker in str(exc).lower() for marker in ('connection aborted','connection reset','timed out','temporarily unavailable'))
                if attempt or not transient:raise
                time.sleep(.5)

    def _query(self, statement, params=()):
        from databricks import sql
        from databricks.sdk.core import Config, oauth_service_principal
        host=os.environ['DATABRICKS_SERVER_HOSTNAME']
        options=dict(server_hostname=host,
                     http_path='/sql/1.0/warehouses/'+os.environ['DATABRICKS_WAREHOUSE_ID'],
                     catalog=os.getenv('DATABRICKS_CATALOG','hackathon'),
                     schema=os.getenv('DATABRICKS_SCHEMA','gold'),
                     use_inline_params=False)
        if os.getenv('DATABRICKS_AUTH_TYPE','oauth-m2m')=='oauth-m2m':
            provider=oauth_provider(host,os.environ['DATABRICKS_CLIENT_ID'],os.environ['DATABRICKS_CLIENT_SECRET'],os.getenv('DATABRICKS_OAUTH_SCOPES','sql'))
            options['credentials_provider']=lambda:provider
        else:
            options['access_token']=os.environ['DATABRICKS_TOKEN']
        with sql.connect(**options) as conn:
            with conn.cursor() as cur:
                cur.execute(statement,parameters=list(params))
                names=[c[0] for c in cur.description]
                return [dict(zip(names,map(scalar,row))) for row in cur.fetchall()]


@lru_cache(maxsize=4)
def oauth_provider(host,client_id,client_secret,scopes):
    from databricks.sdk.core import Config, oauth_service_principal
    config=Config(host='https://'+host,client_id=client_id,client_secret=client_secret,auth_type='oauth-m2m',scopes=scopes.split())
    return oauth_service_principal(config)


class Demo:
    mode = 'demo'

    def status(self):return {'latest_reading_date':datetime.now(ZoneInfo('Asia/Kolkata')).date().isoformat(),'interval_forecast_available':True}
    def reference_date(self):return date.fromisoformat(self.status()['latest_reading_date'])

    def network_locations(self):
        return [dict(division=c['division'],sub_division=c.get('sub_division'),feeder_name=c['feeder_name'],transformer_name=c.get('transformer_name')) for c in self.consumers()]

    def network_demand(self,day,division=None,sub_division=None,feeder_name=None):
        slots={}
        for c in self.consumers():
            if division is not None and c['division']!=division:continue
            if sub_division is not None and c.get('sub_division')!=sub_division:continue
            if feeder_name is not None and c.get('feeder_name')!=feeder_name:continue
            for r in self.intervals(c['meter_code'],day,day):
                slot=slots.setdefault(r['interval_start_ts'],dict(interval_start_ts=r['interval_start_ts'],system_kwh_15min=0,reporting_meters=0))
                slot['system_kwh_15min']+=r['kwh_import']
                slot['reporting_meters']+=1
        return sorted(slots.values(),key=lambda r:r['interval_start_ts'])

    def location_demand(self,group_by,day):
        grouped={}
        for c in self.consumers():
            location=c['division']
            if group_by in ('sub_division','feeder'):location+=' / '+c.get('sub_division','West')
            if group_by=='feeder':location+=' / '+c['feeder_name']
            group=grouped.setdefault(location,{'slots':{},'meters':set(),'reading_count':0})
            group['meters'].add(c['meter_code'])
            for r in self.intervals(c['meter_code'],day,day):
                stamp=r['interval_start_ts']
                group['slots'][stamp]=group['slots'].get(stamp,0)+r['kwh_import']
                group['reading_count']+=1
        result=[]
        for location,g in grouped.items():
            peak=max(g['slots'],key=g['slots'].get)
            result.append(dict(location=location,energy_kwh=sum(g['slots'].values()),peak_kw=g['slots'][peak]*4,peak_at=peak,observed_slots=len(g['slots']),reporting_meters=len(g['meters']),reading_count=g['reading_count']))
        return sorted(result,key=lambda r:r['energy_kwh'],reverse=True)

    def queue_alerts(self, start, end):
        return [dict(meter_code=c['meter_code'], **a) for c in self.consumers() for a in self.anomalies(c['meter_code'],start,end)]

    def consumers(self):
        names = ['Aarav Sharma', 'Meera Patel', 'Rohan Das', 'Ananya Rao', 'Vikram Singh', 'Isha Joshi', 'Arjun Nair', 'Neha Gupta']
        return [dict(meter_code=f'MTR-{1042+i}', contract_account_code=f'UC-2048-{7310+i}', display_name=n,
                     tariff_category='Residential' if i < 6 else 'Commercial', feeder_name=['Baner North', 'Aundh East', 'Pashan West'][i % 3],
                     division='Pune Urban', section='West', sub_division='West', transformer_name='DT-'+str(i%3+1), segment_name=['Evening-peaking', 'High baseload', 'Low-usage', 'High-variability'][i % 4],
                     expected_month_kwh=round(342.6 + i * 62.4, 1), expected_next_day_kwh=round(11.8+i*2.2,1),
                     expected_month_bill=round((342.6+i*62.4)*7.5+85, 2), rate_per_kwh=7.5,
                     recent7_avg_daily_kwh=11.1+i*2, prior28_avg_daily_kwh=10.2+i*1.4, usage_trend_ratio=1.09+i*.025,
                     bill_shock_risk='High' if i in [1,4,6] else 'Watch' if i==0 else 'Low',
                     last_anomaly_severity='High' if i in [1,4,6] else 'Medium',
                     last_anomaly_explanation='Evening usage is above the recent baseline.',
                     last_anomaly_date=datetime.now(ZoneInfo('Asia/Kolkata')).date().isoformat(), anomaly_days_30d=2+i,
                     forecast_for_date=(datetime.now(ZoneInfo('Asia/Kolkata')).date()+timedelta(days=1)).isoformat(),
                     dr_opportunity_score=round(.85-i*.06,2), est_shiftable_kwh_per_day=round(1.4+i*.18,2),
                     primary_recommendation='Move flexible evening loads to daytime or after 10 pm.',
                     contract_load=5, sanctioned_load_kw=5) for i,n in enumerate(names)]

    def profile(self, meter):
        return next((c for c in self.consumers() if c['meter_code']==meter), None)

    def intervals(self, meter, start, end):
        offset = int(meter[-2:])-42
        result = []
        for day in range((end-start).days+1):
            d = start+timedelta(days=day)
            for slot in range(96):
                h = slot/4
                kwh = (.045+.08*math.exp(-((h-8)/2)**2)+.28*math.exp(-((h-19)/2.1)**2)+.017*(1+math.sin(slot*1.3+d.day)))*(1+offset*.17)
                result.append(dict(interval_start_ts=f'{d.isoformat()}T{slot//4:02}:{slot%4*15:02}:00',
                                   kwh_import=round(kwh,4),v_r=round(230+3*math.sin(slot*.23),1), v_y=None,v_b=None))
        return result

    def bills(self, account):
        offset = int(account[-4:])-7310
        today = datetime.now(ZoneInfo('Asia/Kolkata')).date()
        result=[]
        for i in range(6):
            idx=today.year*12+today.month-2-i
            year, month=divmod(idx,12)
            units=round(310+offset*48+22*math.sin(i+1),1)
            result.append(dict(posting_month=year*100+month+1, net_units_kwh=units, net_billed_amount=round(units*7.5+85,2)))
        return result

    def anomalies(self, meter, start, end):
        items=[('Evening spike','Medium','Your evening consumption was 24% above your usual pattern.','Try running your washing machine outside the 6–10 pm peak window.'),
               ('Night usage','Low','A steady overnight load may be contributing to your bill.','Check standby appliances and review your AC timer.')]
        return [dict(usage_date=(datetime.now(ZoneInfo('Asia/Kolkata')).date()-timedelta(days=i)).isoformat(),severity=s,explanation=e,recommended_action=a,top_bucket=t,actual_kwh=13.8,expected_kwh=11.1)
                for i,(t,s,e,a) in enumerate(items) if start <= datetime.now(ZoneInfo('Asia/Kolkata')).date()-timedelta(days=i) <= end]

    def forecast(self, meter, day):
        return [dict(interval_start_ts=r['interval_start_ts'], forecast_kwh=round(r['kwh_import']*1.04,4),kwh_import=None,model_name='Illustrative seasonal baseline') for r in self.intervals(meter,day,day)]

    def outages(self, meter, start, end):
        return []

    def area_outages(self,meter,now,since):return []
    def network_outages(self,now,since):return []

    def events(self, meter, start, end):
        return []

    def system(self, day):
        rows=self.intervals('MTR-1042',day,day)
        return [dict(interval_start_ts=r['interval_start_ts'],system_kwh_15min=round(r['kwh_import']*12.76,3),reporting_meters=8) for r in rows]

    def dr(self):
        return [dict(meter_code=c['meter_code'],dr_opportunity_score=c['dr_opportunity_score'],est_shiftable_kwh_per_day=c['est_shiftable_kwh_per_day']) for c in self.consumers()]


class Databricks:
    mode = 'databricks'
    def __init__(self):
        transport=os.getenv('DATABRICKS_TRANSPORT','jdbc')
        if transport not in ('jdbc','sql-connector'):raise ValueError('Invalid Databricks transport')
        self.db=SQLConnector() if transport=='sql-connector' else JDBC()
    @staticmethod
    @lru_cache(maxsize=2)
    def _status(bucket):
        db=Databricks().db
        latest=db.query(queries.LATEST_READING)[0]['latest_date']
        tables=db.query(queries.AVAILABLE_TABLES)
        return {'latest_reading_date':str(latest) if latest else None,'interval_forecast_available':any(r.get('tableName')=='ml_interval_forecast' for r in tables)}
    def status(self):return self._status(int(time.time()//300))
    def reference_date(self):
        latest=self.status()['latest_reading_date']
        return date.fromisoformat(latest) if latest else datetime.now(ZoneInfo('Asia/Kolkata')).date()
    def consumers(self): return self.db.query(queries.CONSUMERS)
    def network_locations(self):return self.db.query(queries.NETWORK_LOCATIONS)
    def network_demand(self,day,division=None,sub_division=None,feeder_name=None):
        return self.db.query(queries.NETWORK_DEMAND,(day.isoformat(),division,division,sub_division,sub_division,feeder_name,feeder_name))

    def location_demand(self,group_by,day): return self.db.query(queries.LOCATION_DEMAND,(group_by,day.isoformat()))
    def profile(self,meter): return next(iter(self.db.query(queries.PROFILE,(meter,))),None)
    def intervals(self,meter,start,end): return self.db.query(queries.INTERVALS,(meter,start.isoformat(),end.isoformat()))
    def bills(self,account): return self.db.query(queries.BILLS,(account,))
    def anomalies(self,meter,start,end): return self.db.query(queries.ANOMALIES,(meter,start.isoformat(),end.isoformat()))
    def forecast(self,meter,day):
        if not self.status()['interval_forecast_available']:return []
        return self.db.query(queries.FORECAST,(meter,day.isoformat()))
    def outages(self,meter,start,end): return self.db.query(queries.OUTAGES,(meter,start.isoformat(),end.isoformat()))
    def area_outages(self,meter,now,since):return self.db.query(queries.AREA_OUTAGES,(meter,now.isoformat(),since.isoformat(),since.isoformat()))
    def network_outages(self,now,since):return self.db.query(queries.NETWORK_OUTAGES,(now.isoformat(),since.isoformat(),since.isoformat()))
    def events(self,meter,start,end): return self.db.query(queries.EVENTS,(meter,start.isoformat(),end.isoformat()))
    def system(self,day): return self.db.query(queries.SYSTEM,(day.isoformat(),))
    def dr(self): return self.db.query(queries.DR)
    def queue_alerts(self,start,end): return self.db.query(queries.QUEUE_ALERTS,(start.isoformat(),end.isoformat()))


def repository():
    mode=os.getenv('DATA_MODE','demo')
    if mode not in ('demo','databricks'): raise ValueError('Invalid DATA_MODE')
    return Demo() if mode=='demo' else Databricks()
