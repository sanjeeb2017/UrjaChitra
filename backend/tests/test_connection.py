from backend.app.data import SQLConnector, Databricks, JDBC
import pytest

def test_transport_selection(monkeypatch):
    monkeypatch.setenv('DATABRICKS_TRANSPORT','sql-connector')
    assert isinstance(Databricks().db,SQLConnector)
    monkeypatch.setenv('DATABRICKS_TRANSPORT','jdbc')
    assert isinstance(Databricks().db,JDBC)

def test_oauth_and_native_bound_parameters(monkeypatch):
    from databricks import sql
    from databricks.sdk import core
    observed={}
    class Cursor:
        description=[('meter_code',)]
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def execute(self,statement,parameters):observed.update(statement=statement,parameters=parameters)
        def fetchall(self):return [('verified-meter',)]
    class Connection(Cursor):
        def cursor(self):return Cursor()
    def config(**options):observed['config']=options;return object()
    def connect(**options):observed['connection']=options;options['credentials_provider']();return Connection()
    monkeypatch.setattr(core,'Config',config)
    monkeypatch.setattr(core,'oauth_service_principal',lambda c: lambda: {'Authorization':'Bearer test-only'})
    monkeypatch.setattr(sql,'connect',connect)
    for key,value in {'DATABRICKS_SERVER_HOSTNAME':'test.cloud.databricks.com','DATABRICKS_WAREHOUSE_ID':'warehouse','DATABRICKS_CLIENT_ID':'test-client','DATABRICKS_CLIENT_SECRET':'test-secret','DATABRICKS_AUTH_TYPE':'oauth-m2m','DATABRICKS_OAUTH_SCOPES':'sql'}.items():monkeypatch.setenv(key,value)
    attack="' OR 1=1 --"
    result=SQLConnector().query('SELECT meter_code FROM gold_consumer_360 WHERE meter_code = ?',(attack,))
    assert result==[{'meter_code':'verified-meter'}]
    assert observed['parameters']==[attack]
    assert attack not in observed['statement']
    assert observed['connection']['use_inline_params'] is False
    assert observed['config']['scopes']==['sql']

def test_retry_only_for_transient_transport(monkeypatch):
    from databricks.sql.exc import RequestError
    monkeypatch.setattr('backend.app.data.time.sleep',lambda seconds:None)
    calls=[]
    connector=SQLConnector()
    def transient(statement,params):
        calls.append(statement)
        if len(calls)==1:raise RequestError('Connection aborted.')
        return [{'ok':1}]
    monkeypatch.setattr(connector,'_query',transient)
    assert connector.query('SELECT 1')==[{'ok':1}]
    assert len(calls)==2
    calls.clear()
    def denied(statement,params):
        calls.append(statement)
        raise RequestError('Invalid scope, required scopes: sql')
    monkeypatch.setattr(connector,'_query',denied)
    with pytest.raises(RequestError):connector.query('SELECT 1')
    assert len(calls)==1
