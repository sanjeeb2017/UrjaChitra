"""Read-only connectivity check. Never prints tokens, secrets or customer rows."""
import logging
import os
import sys
import httpx
from backend.app.main import repository

def main():
    logging.disable(logging.CRITICAL)
    host='https://'+os.environ['DATABRICKS_SERVER_HOSTNAME']
    scope=os.getenv('DATABRICKS_OAUTH_SCOPES','sql')
    with httpx.Client(timeout=30) as client:
        response=client.post(host+'/oidc/v1/token',
            auth=(os.environ['DATABRICKS_CLIENT_ID'],os.environ['DATABRICKS_CLIENT_SECRET']),
            data={'grant_type':'client_credentials','scope':scope})
        if response.status_code!=200:
            print(f'OAuth rejected scope {scope!r} (HTTP {response.status_code}). Check client scope assignment and credentials with your Databricks administrator.')
            return 1
        print('OAuth token issued successfully; token is not displayed.')
    try:
        connection=repository().db.query('SELECT current_catalog() AS catalog_name, current_schema() AS schema_name')
        counts=repository().db.query('SELECT COUNT(*) AS consumer_count FROM gold_consumer_360')
        print('Warehouse connection:',connection)
        print('Consumer serving table:',counts)
        return 0
    except Exception as exc:
        print(f'Warehouse verification failed ({type(exc).__name__}). Check sql scope, warehouse CAN USE, catalog/schema USE, and table SELECT permissions.')
        return 1

if __name__=='__main__':sys.exit(main())
