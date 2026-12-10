"""Isolated Linux image smoke checks. Never mount the working app or its data."""
import json
from pathlib import Path
import re
import subprocess
import time
import uuid
import httpx

IMAGE = 'urjachitra:2026-12-10'
ARTIFACTS = Path(__file__).resolve().parents[1] / 'artifacts'


def docker(*args):
    return subprocess.check_output(['docker', *args], text=True).strip()


def main():
    suffix = uuid.uuid4().hex[:10]
    name = 'urjachitra-validation-' + suffix
    volume = name + '-data'
    report = {'image': IMAGE, 'mode': 'isolated-demo'}
    docker('volume', 'create', volume)

    def start():
        docker('run', '-d', '--name', name, '--read-only',
               '--tmpfs', '/tmp:rw,noexec,nosuid,size=128m,mode=1777',
               '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges:true',
               '-p', '127.0.0.1::8000', '-e', 'DATA_MODE=demo',
               '-e', 'COOKIE_SECURE=false', '--mount',
               f'type=volume,src={volume},dst=/data', IMAGE)
        port = json.loads(docker('inspect', name))[0]['NetworkSettings']['Ports']['8000/tcp'][0]['HostPort']
        base = 'http://127.0.0.1:' + port
        for _ in range(90):
            try:
                if httpx.get(base + '/api/health', timeout=3).status_code == 200:
                    return base
            except httpx.HTTPError:
                pass
            time.sleep(1)
        raise RuntimeError('Container failed to start.')

    def login(client, role):
        response = client.post('/api/auth/login', json={
            'identity': role + '@demo.urja', 'password': 'Demo@12345', 'role': role})
        response.raise_for_status()
        client.headers['X-CSRF-Token'] = response.json()['csrf']

    try:
        base = start()
        with httpx.Client(base_url=base, timeout=30) as consumer, httpx.Client(base_url=base, timeout=30) as operator:
            html = consumer.get('/')
            assert html.status_code == 200
            asset = re.search(r'src="(/assets/[^"]+\.js)"', html.text).group(1)
            assert consumer.get(asset).status_code == 200
            report['frontend_and_health'] = True
            login(consumer, 'consumer')
            ticket = consumer.post('/api/tickets', json={
                'category': 'Billing', 'description': 'Isolated Docker packaging validation ticket.',
                'urgency': 'Normal'})
            ticket.raise_for_status()
            reference = ticket.json()['id']
            contact = consumer.put('/api/consumer/billing-details', json={
                'name': 'Docker Validation', 'address': '12 Test Road, Pune 411001'})
            contact.raise_for_status()
            bills = consumer.get('/api/consumer/bills').json()
            pdf = consumer.get('/api/consumer/bills/' + str(bills[1]['posting_month']) + '/download')
            assert pdf.status_code == 200 and pdf.content.startswith(b'%PDF')
            report['pdf_fonts_and_billing'] = True
            login(operator, 'operator')
            changed = operator.patch('/api/tickets/' + reference, json={
                'status': 'Resolved', 'comment': 'Verified inside Linux Docker.',
                'resolution': 'Packaging check complete.'})
            changed.raise_for_status()
            assert consumer.get('/api/tickets/' + reference).json()['status'] == 'Resolved'
            assert operator.get('/api/operator/performance').status_code == 200
            report['auth_csrf_tickets_and_manager_api'] = True
        check = "import os; from pathlib import Path; from databricks import sql; from databricks.sdk.core import Config; assert os.getuid()==10001; assert not Path('/app/.env').exists(); assert not Path('/app/urjachitra-live.sqlite3').exists(); assert not Path('/app/ticket').exists(); print('verified')"
        assert docker('exec', name, 'python', '-c', check) == 'verified'
        report['non_root_no_baked_local_state_sql_imports'] = True
        docker('rm', '-f', name)
        base = start()
        with httpx.Client(base_url=base, timeout=30) as consumer:
            login(consumer, 'consumer')
            assert consumer.get('/api/tickets/' + reference).json()['resolution'] == 'Packaging check complete.'
            assert consumer.get('/api/consumer/billing-details').json()['name'] == 'Docker Validation'
        report['state_survives_container_recreation'] = True
        for _ in range(45):
            if json.loads(docker('inspect', name))[0]['State']['Health']['Status'] == 'healthy':
                report['docker_healthcheck'] = True
                break
            time.sleep(1)
        assert report.get('docker_healthcheck')
        ARTIFACTS.mkdir(exist_ok=True)
        (ARTIFACTS / 'docker-validation.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(report))
    finally:
        subprocess.run(['docker', 'rm', '-f', name], capture_output=True)
        subprocess.run(['docker', 'volume', 'rm', volume], check=True, capture_output=True)


if __name__ == '__main__':
    main()
