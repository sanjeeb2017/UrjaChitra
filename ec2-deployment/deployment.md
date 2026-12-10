# UrjaChitra: deploy to AWS EC2 with Docker

This creates a **separate AWS installation**. It does not change the working Windows app, its environment, credentials or data. Cloud storage starts empty unless you deliberately follow the optional migration section.

## 1. Deployment package

All deployment files are isolated in **ec2-deployment/**. Copy this entire folder to deploy the prebuilt image; the application source is not needed on EC2. Run EC2 commands from the copied package directory, here /opt/urjachitra. Rebuilding the image is the one operation that still needs the parent repository's backend and frontend source.

    ec2-deployment/
      README.md
      deployment.md
      compose.ec2.yaml
      Dockerfile
      Dockerfile.dockerignore
      requirements-prod.txt
      deploy/
        Caddyfile
        .env.ec2.example
        snapshot_local.py
      scripts/
        docker_smoke.py
      artifacts/
        urjachitra-2026-12-10-linux-amd64.tar.gz
        urjachitra-2026-12-10-linux-amd64.tar.gz.sha256
        image-build-info.json
        docker-validation.json


| File / artifact | Purpose |
| --- | --- |
| Dockerfile | React/Vite build plus a non-root Python/FastAPI runtime |
| Dockerfile.dockerignore | Excludes credentials, local databases, tickets, profiles and caches from the build context |
| requirements-prod.txt | Production dependencies; local requirements are unchanged |
| compose.ec2.yaml | App, HTTPS proxy, persistent storage, restart policies and log rotation |
| deploy/Caddyfile | HTTPS termination and same-origin reverse proxy |
| deploy/.env.ec2.example | EC2 configuration template, without the real secret |
| deploy/snapshot_local.py | Optional local migration snapshot utility |
| artifacts/urjachitra-2026-12-10-linux-amd64.tar.gz | Portable Docker image |
| artifacts/urjachitra-2026-12-10-linux-amd64.tar.gz.sha256 | Archive checksum |
| artifacts/image-build-info.json | Exact image ID, platform and archive metadata |
| artifacts/docker-validation.json | Isolated container validation results |

Image tag: **urjachitra:2026-12-10**. Platform: **Linux/amd64**. Use an Intel/AMD EC2 instance, not ARM/Graviton. ARM needs a separately built and tested image.

    Browser -- HTTPS:443 --> Caddy -- private HTTP:8000 --> UrjaChitra frontend/API
                                                              |             |
                                                   Databricks HTTPS:443   /data volume
                                                   OAuth + warehouse     SQLite + JSON

The frontend and API share an origin. Databricks remains the read-only analytics source. Users, sessions, budgets, acknowledgements and planned outages remain in SQLite. Tickets/comments and contact details remain local JSON. All mutable state lives in an EBS-backed Docker volume, not in the image.

Use **one EC2 host, one app container and one Uvicorn worker**. The current SQLite/file-store implementation is not designed for multiple app replicas/workers. Move state to shared transactional storage before horizontal scaling. This single-host deployment is not highly available.

## 2. Prerequisites

- AWS permission to create EC2, encrypted EBS, security groups and an Elastic IP.
- A hostname you control, such as energy.yourcompany.com.
- An SSH key pair, or an existing Systems Manager access path.
- Your Databricks service principal's current secret and OAuth scope sql.
- Warehouse CAN USE, catalog/schema USE and SELECT permissions on the application serving tables.
- If Databricks has an IP access list, allow the EC2 Elastic IP or NAT egress IP. Private workspaces also require private routing/DNS.

Your confirmed instance OS/architecture is **Amazon Linux 2023.12 (VERSION_ID=2023), x86_64**. It is compatible with the supplied image; no rebuild is required.

Suggested starting instance: **Amazon Linux 2023 x86_64, t3.medium (2 vCPU / 4 GiB), 30 GiB encrypted gp3 EBS**. This is a demonstration starting point, not a load-tested capacity guarantee. Choose a region near users/Databricks; ap-south-1 is one option. EC2, EBS, public IPv4, traffic and Databricks have ongoing costs.

This guide uses public EC2 with Caddy. **App port 8000 is not published** by the production Compose configuration.

## 3. Build/export the image locally

Run **PowerShell from the project root**. Docker Desktop must use Linux containers:

    docker desktop start
    docker info --format '{{.OSType}}/{{.Architecture}}'
    docker buildx build --platform linux/amd64 --load -f ec2-deployment/Dockerfile -t urjachitra:2026-12-10 .
    docker image inspect urjachitra:2026-12-10 --format '{{.Id}} {{.Os}}/{{.Architecture}}'

The image contains no local .env, Databricks credentials, account database, tickets or profiles. Credentials are supplied at runtime. Java/JDBC is not required: this image uses the native Databricks SQL connector.

Frontend dependencies use npm ci and the lockfile. Python top-level versions match the tested runtime, while transitive dependencies and base-image tags can change in future builds. Preserve the exported artifact/image ID for exact rollback.

The supplied compressed archive is ready to transfer. To export a future build:

    New-Item -ItemType Directory -Force ec2-deployment/artifacts | Out-Null
    docker image save --output ec2-deployment/artifacts/urjachitra-2026-12-10-linux-amd64.tar urjachitra:2026-12-10

Docker loads both .tar and .tar.gz save archives. Do not use docker export, which discards image configuration.

Optional isolated preview, using another port and a separate volume:

    docker run -d --name urjachitra-preview -p 127.0.0.1:18081:8000 -e DATA_MODE=demo -e COOKIE_SECURE=false --mount type=volume,src=urjachitra_preview_data,dst=/data urjachitra:2026-12-10
    curl.exe http://127.0.0.1:18081/api/health

Visit http://127.0.0.1:18081. Demo logins: operator@demo.urja or consumer@demo.urja, password Demo@12345. They are disabled in live mode. When finished:

    docker rm -f urjachitra-preview

The preview volume is retained. Never mount your local project/live database into the preview.

## 4. Create EC2, networking and DNS

In the AWS console:

1. Choose the AWS region and launch an instance named urjachitra.
2. Select **Amazon Linux 2023, 64-bit x86** and t3.medium or a larger x86 instance. Your existing Amazon Linux 2023 x86_64 instance can be used; there is no need to recreate it.
3. Select/create the SSH key pair. Store its private key outside this project.
4. Select a public subnet with an Internet Gateway route and public IPv4 access.
5. Set at least 30 GiB encrypted gp3 EBS. Consider disabling **Delete on termination** for the data-bearing disk. Docker volumes cannot survive deletion of their underlying disk.
6. Require **IMDSv2** in advanced settings. The archive workflow needs no AWS IAM role. Add a scoped role only for services you use, such as SSM, ECR, S3 backups or CloudWatch.
7. Configure the security group below.
8. Launch EC2, allocate an Elastic IP and associate it with the instance.
9. Create a DNS **A record** from your hostname to the Elastic IP. Do not create an AAAA record unless IPv6 works end-to-end.

| Direction | Port | Source / destination |
| --- | --- | --- |
| Inbound SSH | TCP 22 | Your administrator public IP /32 |
| Inbound HTTP | TCP 80 | Internet, for certificate validation and HTTPS redirects |
| Inbound HTTPS | TCP 443 | Intended users; public sites normally use 0.0.0.0/0 |
| Inbound app/database | 8000 / DB ports | **No inbound rule** |
| Outbound | Default allow initially | Downloads, DNS, ACME and Databricks HTTPS; tighten with your network team |

## 5. Install Docker on your Amazon Linux 2023 instance

**Confirmed from your instance:** Amazon Linux 2023.12.20261209, ID=amzn, VERSION_ID=2023, architecture x86_64. The prebuilt Linux/amd64 image is compatible. A Debian-based container can run on an Amazon Linux Docker host; the host and container distributions do not have to match.

Use **ec2-user** for the standard Amazon Linux AMI. If you configured a different SSH login, use that account instead. Do not run Ubuntu apt-get commands or configure Ubuntu repositories on this instance.

### 5.1 Connect and check the host

Your successful connection uses:

- Local key: C:\Users\s1343254\Downloads\hackathon.pem
- EC2 login: ec2-user
- Current public IP: 13.203.227.206

Use the current instance IP if it changes; a public IP is not necessarily an Elastic IP.

#### Windows key permissions: "Load key ...: bad permissions"

If OpenSSH rejects the private key, run this in **PowerShell on Windows**. It removes inherited/broad file permissions and grants read access to your current Windows account:

    $keyPath = "C:\Users\s1343254\Downloads\hackathon.pem"
    $account = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
    $acl = Get-Acl -LiteralPath $keyPath
    $acl.SetAccessRuleProtection($true, $false)
    foreach ($rule in @($acl.Access)) {
        [void]$acl.RemoveAccessRuleSpecific($rule)
    }
    $permission = [System.Security.AccessControl.FileSystemAccessRule]::new(
        $account, "Read", "Allow"
    )
    $acl.AddAccessRule($permission)
    Set-Acl -LiteralPath $keyPath -AclObject $acl

If changing permissions returns Access denied, open PowerShell as Administrator under the same Windows account and repeat. Do not run these commands on EC2 or upload the private key.

#### First SSH connection: accepting the host key

Use an interactive PowerShell/VS Code terminal:

    ssh -i "C:\Users\s1343254\Downloads\hackathon.pem" ec2-user@13.203.227.206

If prompted "Are you sure you want to continue connecting (yes/no/[fingerprint])?", confirm the fingerprint belongs to your EC2 instance, type the complete word **yes**, then press Enter. Establishing SSH first saves the host key so SCP normally does not ask again. If the terminal cannot accept input, open a regular PowerShell terminal instead of a read-only task/output pane.

#### General connection template

From **PowerShell**, replace the private-key path and Elastic IP:

    ssh -i "C:\Keys\urjachitra.pem" ec2-user@EC2_ELASTIC_IP

The remaining commands in this section run in **Bash on EC2**:

    cat /etc/os-release
    uname -m
    whoami
    free -h
    df -h /

Expected: ID=amzn, VERSION_ID=2023, x86_64, and normally ec2-user. Check that memory/disk meet section 2. The supplied image is not a native ARM image; if deploying another instance later, repeat the architecture check.

### 5.2 Install Docker Engine from the Amazon Linux repository

    sudo dnf install -y docker ca-certificates nano
    if ! command -v curl >/dev/null 2>&1; then sudo dnf install -y curl-minimal; fi
    sudo systemctl enable --now docker
    sudo usermod -aG docker ec2-user
    exit

If using a custom SSH account, substitute its name in usermod. Reconnect with the SSH command from section 5.1 so the new group membership takes effect, then run:

    docker version
    sudo systemctl is-active docker

The Docker command should show both Client and Server, and systemctl should show active. If access to the Docker socket is denied, reconnect again and check the output of groups. Docker group membership grants administrative control of the host; restrict it to administrators.

### 5.3 Install the Docker Compose CLI plugin

Check first:

    docker compose version

If a working modern Compose plugin is already installed, retain it and skip the download. The Amazon Linux Docker Engine package does not necessarily include Compose. Use the official standalone CLI plugin below, not the Ubuntu docker-compose-plugin package repository. Buildx is not required on EC2 to load and run the supplied prebuilt image.

The following pins Compose **v5.8.1** for Linux x86_64. The download URL and published SHA-256 were checked while updating this guide:

    compose_download_dir=$(mktemp -d)
    curl --fail --location --retry 3 https://github.com/docker/compose/releases/download/v5.8.1/docker-compose-linux-x86_64 --output "$compose_download_dir/docker-compose-linux-x86_64"
    printf '%s  %s\n' 'cf2713394ca63900da5d00e0be12045634cea93a504e1ab2f2ae24eed7f2d359' "$compose_download_dir/docker-compose-linux-x86_64" | sha256sum --check -

**Continue only if the checksum reports OK.** If downloading fails or the checksum differs, do not install that file. GitHub access is needed for this step.

    sudo install -d -m 0755 /usr/local/lib/docker/cli-plugins
    sudo install -m 0755 "$compose_download_dir/docker-compose-linux-x86_64" /usr/local/lib/docker/cli-plugins/docker-compose
    docker compose version

Expected: Docker Compose version v5.8.1. Future upgrades should pin and verify the new release checksum rather than silently downloading a changing latest URL.

#### If Docker still says 'compose' is not a docker command

An `unknown flag: --env-file` error can also indicate that Compose is missing. Confirm with `docker compose version` before trying to start the application.

If the system-wide installation above is not discovered, install the verified binary in **ec2-user's plugin directory**. Run as ec2-user, without sudo:

    mkdir -p "${DOCKER_CONFIG:-$HOME/.docker}/cli-plugins"
    install -m 0755 /usr/local/lib/docker/cli-plugins/docker-compose "${DOCKER_CONFIG:-$HOME/.docker}/cli-plugins/docker-compose"
    docker compose version

If you followed the troubleshooting commands that downloaded the binary to `/tmp/docker-compose` and its checksum reported OK, you can instead use that verified file:

    mkdir -p "${DOCKER_CONFIG:-$HOME/.docker}/cli-plugins"
    install -m 0755 /tmp/docker-compose "${DOCKER_CONFIG:-$HOME/.docker}/cli-plugins/docker-compose"
    docker compose version

Use `docker compose` as the same ec2-user account afterwards; sudo uses a different user configuration directory.

If Compose is still not recognized, collect these diagnostics before continuing:

    "${DOCKER_CONFIG:-$HOME/.docker}/cli-plugins/docker-compose" version
    docker --version
    docker --help

Once `docker compose version` succeeds, continue with section 5.4 for a fresh deployment. If you already uploaded the package and configured .env.ec2, resume with:

    cd /opt/urjachitra
    docker compose --env-file .env.ec2 -f compose.ec2.yaml config --quiet

No output means configuration validation passed. Only after successful validation, start and check the services:

    docker compose --env-file .env.ec2 -f compose.ec2.yaml up -d
    docker compose --env-file .env.ec2 -f compose.ec2.yaml ps

Official references:

- Amazon Linux Docker setup: https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-docker.html
- Compose manual plugin installation: https://docs.docker.com/compose/install/linux/#install-the-plugin-manually
- Pinned release: https://github.com/docker/compose/releases/tag/v5.8.1
- Published checksum: https://github.com/docker/compose/releases/download/v5.8.1/docker-compose-linux-x86_64.sha256

### 5.4 Create the deployment directories

These commands assign ownership to your current SSH user:

    sudo install -d -o "$(id -un)" -g "$(id -gn)" -m 0750 /opt/urjachitra
    install -d -m 0750 /opt/urjachitra/deploy
    install -d -m 0700 /opt/urjachitra/backups

Then continue with section 6. The remaining Compose, image-load, HTTPS, Databricks, provisioning, backup and rollback steps are unchanged.

### Ubuntu alternative (not for your current instance)

For a future Ubuntu 24.04 x86_64 instance only, the usual SSH user is ubuntu. Install using the official Ubuntu Docker repository below instead of section 5.2/5.3:

    sudo apt-get update
    sudo apt-get install -y ca-certificates curl nano
    sudo install -m 0755 -d /etc/apt/keyrings
    sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
    sudo chmod a+r /etc/apt/keyrings/docker.asc
    . /etc/os-release
    printf 'deb [arch=%s signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu %s stable\n' "$(dpkg --print-architecture)" "$VERSION_CODENAME" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
    sudo apt-get update
    sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
    sudo systemctl enable --now docker
    sudo usermod -aG docker ubuntu
    exit

Reconnect as ubuntu, verify docker version / docker compose version, and create the directories from section 5.4. Substitute ubuntu in the subsequent SSH/SCP examples only when using Ubuntu. Other Linux distributions need their own installation procedure.

## 6. Transfer and load

### 6.1 Ensure the upload directory exists

The SCP errors "realpath /opt/urjachitra/: No such file" and "path canonicalization failed" mean the destination directory does not exist. Authentication has succeeded; create the directory before retrying.

Run this from **PowerShell on Windows** for your current instance:

    ssh -i "C:\Users\s1343254\Downloads\hackathon.pem" ec2-user@13.203.227.206 "sudo install -d -o ec2-user -g ec2-user -m 0750 /opt/urjachitra"

This also gives ec2-user permission to upload into the directory. It can be rerun if the directory was already created in section 5.4.

### 6.2 Upload from the local project folder

Your working command, run from **PowerShell**:

    cd "C:\Users\s1343254\OneDrive - Syngenta\Projects\Urjachitra"
    scp -r -i "C:\Users\s1343254\Downloads\hackathon.pem" ec2-deployment/. ec2-user@13.203.227.206:/opt/urjachitra/

You have confirmed this transfer succeeded. There is no need to upload the image again unless it changes.

General template for another instance:

From **PowerShell at the local project root**:

    scp -r -i "C:\Keys\urjachitra.pem" ec2-deployment/. ec2-user@EC2_ELASTIC_IP:/opt/urjachitra/

This copies the complete package, including the hidden configuration template. Copy only the prepared package, not the parent application repository. If you have subsequently created a real .env.ec2 or backups in the package, transfer those only through your approved secret/data migration process.

### 6.3 Verify the uploaded package

Connect from **PowerShell**:

    ssh -i "C:\Users\s1343254\Downloads\hackathon.pem" ec2-user@13.203.227.206

Then run in **Bash on EC2**:

    cd /opt/urjachitra
    ls -la
    ls -la deploy
    ls -lh artifacts

Confirm compose.ec2.yaml, deployment.md, deploy/Caddyfile, deploy/.env.ec2.example, and the image archive/checksum under artifacts/ are present.

To update only this guide on the server after local documentation changes, run from **PowerShell in the local project root**:

    scp -i "C:\Users\s1343254\Downloads\hackathon.pem" ec2-deployment/deployment.md ec2-user@13.203.227.206:/opt/urjachitra/deployment.md

### 6.4 Verify the checksum and load the image

On **EC2**:

    cd /opt/urjachitra/artifacts
    sha256sum -c urjachitra-2026-12-10-linux-amd64.tar.gz.sha256
    docker load --input urjachitra-2026-12-10-linux-amd64.tar.gz
    cd /opt/urjachitra
    docker image inspect urjachitra:2026-12-10 --format '{{.Id}} {{.Os}}/{{.Architecture}}'

For later automation you can instead use private ECR: tag/push the same image, give EC2 pull-only access, authenticate with aws ecr get-login-password, and set URJACHITRA_IMAGE to the ECR URL/digest. ECR is not needed for this archive workflow.

## 7. Configure production

On EC2, ensure ec2-user can write to the deployment directory. This fixes `cp: cannot create regular file '.env.ec2': Permission denied` when the directory is owned by root:

    sudo chown ec2-user:ec2-user /opt/urjachitra
    sudo chmod 750 /opt/urjachitra

Then create and edit the configuration:

    cd /opt/urjachitra
    umask 077
    cp -i deploy/.env.ec2.example .env.ec2
    chmod 600 .env.ec2
    nano .env.ec2

If prompted to overwrite an existing .env.ec2, enter **n** to preserve its settings, then edit it with nano. If that existing file is owned by root and cannot be edited, run `sudo chown ec2-user:ec2-user /opt/urjachitra/.env.ec2`, then repeat chmod and nano above. These ownership changes apply only to the deployment directory and configuration file; do not change ownership recursively on application data.

Save in nano with **Ctrl+O**, **Enter**, then exit with **Ctrl+X**.

Set the following for domain-based HTTPS. If you do not have a domain, use the public-IP overrides in section 7.1 before starting the containers:

- DOMAIN: hostname only, e.g. energy.yourcompany.com, with no scheme/path.
- ACME_EMAIL: certificate/operations contact email.
- DATABRICKS_CLIENT_SECRET: the current authorized secret, entered directly on EC2. It is intentionally not reproduced in the package.
- Confirm the non-secret workspace hostname, client ID, warehouse ID, catalog and schema already supplied in the template.
- Keep DATA_MODE=databricks, DATABRICKS_TRANSPORT=sql-connector, DATABRICKS_AUTH_TYPE=oauth-m2m, DATABRICKS_OAUTH_SCOPES=sql and COOKIE_SECURE=true.
- Leave AI_API_KEY/AI_MODEL blank to keep the existing guided Bijili responses.

Compose enforces live mode and /data paths, and defaults to secure cookies (section 7.1 changes cookies for HTTP testing). Do not publish .env.ec2 or share full docker inspect / expanded docker compose config output: these can expose runtime credentials. Docker administrators can inspect container environment variables. Quote values with spaces or #, and use single quotes for a literal $ in credentials. Keep an encrypted recovery copy separately. A larger deployment can retrieve credentials from Secrets Manager instead of a host file.

The Docker subnet is 172.30.0.0/24. Only Caddy at 172.30.0.3 is trusted for forwarded HTTPS headers. If this overlaps your VPC/Docker routes, change the subnet, both container addresses and FORWARDED_ALLOW_IPS together.

Validate without printing credentials:

    docker compose --env-file .env.ec2 -f compose.ec2.yaml config --quiet

### 7.1 No domain: access using the EC2 public IP

For your current demo, use **http://13.203.227.206**. HTTP leaves login and application traffic unencrypted; restrict access to your public IP for this temporary setup. Use the instance's current public IP if it changes.

Run on **EC2**:

    cd /opt/urjachitra
    nano .env.ec2

Change these entries, preserving your other settings:

    DOMAIN=http://13.203.227.206
    COOKIE_SECURE=false

The explicit `http://` tells Caddy to serve HTTP without requesting a certificate. Keep ACME_EMAIL populated with your contact email because Compose still requires it, even though this mode does not request a certificate.

Next edit the Compose file:

    nano compose.ec2.yaml

Under `services` -> `app` -> `environment`, change the existing COOKIE_SECURE entry to:

    COOKIE_SECURE: "false"

Preserve its indentation. This second change is required: Compose overrides the COOKIE_SECURE value from .env.ec2. No Caddyfile change or Docker image rebuild is needed.

In the **AWS EC2 console**, select the instance -> Security -> its security group -> Edit inbound rules. Allow **HTTP / TCP 80** with source **My IP** (your browser's public IP). Keep SSH restricted to your administrator IP and do not open port 8000. Port 443 is not needed for this HTTP test.

Save each file in nano with **Ctrl+O**, **Enter**, then **Ctrl+X**. Validate and apply on **EC2**:

    docker compose --env-file .env.ec2 -f compose.ec2.yaml config --quiet
    docker compose --env-file .env.ec2 -f compose.ec2.yaml up -d
    docker compose --env-file .env.ec2 -f compose.ec2.yaml ps
    curl --fail http://127.0.0.1/api/health -H 'Host: 13.203.227.206'

Open **http://13.203.227.206** in your browser, explicitly using HTTP. If login does not persist, confirm COOKIE_SECURE is false in both files and rerun up -d. If the browser times out, confirm the current instance IP and the port 80 security group source match your connection.

Continue with the Databricks check in section 8 and account provisioning in section 9; skip the domain/HTTPS checks until you have a domain. Existing Databricks settings and persistent data remain in use.

When you obtain a domain, point its DNS to EC2, set DOMAIN to the hostname only (without http://), restore COOKIE_SECURE=true in .env.ec2 and COOKIE_SECURE: "true" in compose.ec2.yaml, and allow ports 80/443 for intended HTTPS access and certificate validation. Rerun config --quiet and up -d above, then follow section 8's HTTPS checks.

## 8. Start the app and HTTPS

For public-IP HTTP access, use section 7.1's startup and health checks instead of the domain-specific commands below.

Verify DNS points to EC2, then:

    cd /opt/urjachitra
    docker compose --env-file .env.ec2 -f compose.ec2.yaml up -d
    docker compose --env-file .env.ec2 -f compose.ec2.yaml ps
    docker compose --env-file .env.ec2 -f compose.ec2.yaml logs --tail=80 app proxy

Caddy obtains/renews TLS certificates and redirects HTTP to HTTPS. DNS, public ports 80/443 and outbound connectivity must work. Its certificate data lives in a persistent volume.

    curl -I http://energy.yourcompany.com
    curl --fail https://energy.yourcompany.com/api/health

Replace the hostname. Expect an HTTPS redirect and a JSON health result with status ok and mode databricks.

The health endpoint checks **app liveness**, not warehouse readiness. Validate Databricks separately:

    docker compose --env-file .env.ec2 -f compose.ec2.yaml exec -T app python -m backend.check_databricks

The command performs read-only OAuth/warehouse checks and does not print tokens.

As an alternative private preview without a domain, an administrator can run the localhost-only demo preview from section 3 on EC2 and use this SSH tunnel from PowerShell:

    ssh -i "C:\Keys\urjachitra.pem" -L 18081:127.0.0.1:18081 ec2-user@EC2_ELASTIC_IP

Visit http://127.0.0.1:18081 locally. This is a private preview, not production HTTPS. Do not expose insecure-cookie demo mode publicly.

## 9. Provision verified accounts

Fresh production storage has **no demo login**. Provision the first verified operator interactively:

    cd /opt/urjachitra
    docker compose --env-file .env.ec2 -f compose.ec2.yaml exec app python -m backend.provision --email operator@yourcompany.com --name "Utility Operator" --phone 9876543210 --role operator

Use the intended user's actual details. The CLI prompts for a password and confirmation; never pass passwords on command lines.

Manager uses the same authenticated operator account: **profile avatar -> View as -> Manager**. Do not create an unsupported manager database role. Operator 360 appears in Manager view.

After independently verifying ownership, provision a consumer:

    docker compose --env-file .env.ec2 -f compose.ec2.yaml exec app python -m backend.provision --email consumer@example.com --name "Verified Consumer" --phone 9876543211 --role consumer --meter VERIFIED_METER_CODE

Or link an existing self-registration after verification:

    docker compose --env-file .env.ec2 -f compose.ec2.yaml exec app python -m backend.provision --email consumer@example.com --meter VERIFIED_METER_CODE --link-existing

Registration alone does not verify meter ownership. Building/starting the image does not create production accounts.

### 9.1 Sample operator and consumer for this deployment

Live Databricks mode does not enable operator@demo.urja or consumer@demo.urja. Local workstation accounts are not automatically copied to EC2. Create the sample identities on EC2, using a password of at least 10 characters at each interactive prompt:

    cd /opt/urjachitra
    docker compose --env-file .env.ec2 -f compose.ec2.yaml exec app python -m backend.provision --email operator@example.com --name "Sample Operator" --phone 9876543210 --role operator

If this command already reported **Identity provisioned**, the operator exists; do not run it again. Log in with operator@example.com and the password you entered. Manager view is available through the operator profile.

The consumer command below uses the meter CODL1008 from your attempted setup. Its existence has not yet been validated on EC2; use an authorized test meter from your data if different. The operator's Consumer 360 view can help locate a meter once Databricks connectivity works.

    docker compose --env-file .env.ec2 -f compose.ec2.yaml exec app python -m backend.provision --email consumer@example.com --name "Sample Consumer" --phone 9876543211 --role consumer --meter CODL1008

After **Identity provisioned**, log in with consumer@example.com and the password you entered. There is no predefined password for either live account. Consumer provisioning validates the meter against Databricks before creating the identity. If that validation fails, follow section 9.2 and then retry the consumer command.

### 9.2 Consumer creation fails: invalid_client / Client authentication failed

This error means Databricks responded but rejected OAuth client authentication. It does not call for an EC2 security group change. Operator provisioning can succeed because it creates a local identity; consumer provisioning additionally queries Databricks to validate its meter.

On **EC2**, edit the runtime configuration:

    cd /opt/urjachitra
    nano .env.ec2

Check these settings without printing or sharing the secret:

- DATABRICKS_CLIENT_ID must match the Databricks service principal.
- DATABRICKS_CLIENT_SECRET must contain its current OAuth secret value, not REPLACE_ON_EC2, the secret ID, or an expired/revoked secret. Enter it directly in this file. Updating the local workstation's .env does not update EC2.
- DATABRICKS_SERVER_HOSTNAME must identify the correct workspace, without https:// or a path.
- Keep DATABRICKS_AUTH_TYPE=oauth-m2m, DATABRICKS_TRANSPORT=sql-connector and DATABRICKS_OAUTH_SCOPES=sql for this deployment.

Save with Ctrl+O, Enter, then Ctrl+X. Validate and recreate the app so it receives the updated environment. A plain docker compose restart does not reload environment variables from the file. Recreating the app briefly interrupts access but retains its named data volume:

    docker compose --env-file .env.ec2 -f compose.ec2.yaml config --quiet

If validation succeeds:

    docker compose --env-file .env.ec2 -f compose.ec2.yaml up -d --force-recreate app
    docker compose --env-file .env.ec2 -f compose.ec2.yaml exec -T app python -m backend.check_databricks

The check performs read-only OAuth and SQL validation without displaying tokens or customer rows. Expect successful token issuance, a warehouse connection result, and a consumer serving-table count. App health alone does not validate Databricks access.

If OAuth still fails, have the Databricks administrator verify the client ID, active OAuth secret, service principal workspace access, and allowed scopes. If OAuth succeeds but SQL validation fails, check warehouse CAN USE, catalog/schema USE, and table SELECT permissions. Do not broaden EC2 inbound rules to fix authentication errors.

After the check succeeds, retry the consumer provisioning command in section 9.1. A subsequent "Meter does not exist" error requires a valid meter from the configured data source; it is separate from authentication. The pyarrow-not-installed warning is unrelated to invalid_client and does not block this provisioning flow.

## 10. Deployment acceptance checks

At https://YOUR_DOMAIN verify:

1. Operator login/logout and profile editing work; session cookies are Secure and HttpOnly. Saves have no cross-origin/CSRF errors.
2. Division filters, network demand and source dates load from Databricks.
3. Manager view and Operator 360 open. New-install counts can legitimately be zero.
4. A verified test consumer creates a clearly labelled validation ticket; an operator adds comments/resolution and updates status; the consumer sees the update.
5. An older monthly PDF downloads with correct contact details. Latest-month downloads intentionally remain unavailable.
6. Light/dark modes and mobile layout work.
7. Recreate the app and verify the same ticket/profile remain:

       docker compose --env-file .env.ec2 -f compose.ec2.yaml up -d --force-recreate app

8. Test outage notices only with an approved test audience. Leaving every location blank targets **all consumers**; do not publish demo network-wide outages to real customers.

Existing semantics remain: historical readings are not today's demand, next-day reference demand is labelled, and the outstanding-bill example is demo data rather than a payment ledger. Operator workload uses recorded activity rather than formal assignments.

## 11. Persistent storage and backups

Default volume: urjachitra_app_data, mounted at /data.

| Container path | Records |
| --- | --- |
| /data/urjachitra.sqlite3 | Accounts, sessions, budgets, acknowledgements, planned notices |
| /data/ticket/ | Tickets, status, comments, resolution and tracking history |
| /data/customer_details/ | Local profile/billing contacts |

docker compose down retains named volumes. **Do not use docker compose down -v or prune production volumes.** Volumes survive container replacement, not deletion of the underlying disk. Keep off-host backups.

For a consistent backup, stop writes briefly so SQLite and JSON are captured together. Requests may receive 502 during this maintenance window:

    cd /opt/urjachitra
    install -d -m 0700 backups
    docker volume inspect urjachitra_app_data > /dev/null
    backup_name="urjachitra-data-$(date -u +%Y%m%dT%H%M%SZ).tar.gz"
    docker compose --env-file .env.ec2 -f compose.ec2.yaml stop app
    docker run --rm --user 0:0 --entrypoint tar --mount type=volume,src=urjachitra_app_data,dst=/data,readonly --mount type=bind,src="$PWD/backups",dst=/backup urjachitra:2026-12-10 -czf "/backup/$backup_name" -C /data .
    # Restart even if backup failed; investigate the failure afterward.
    docker compose --env-file .env.ec2 -f compose.ec2.yaml start app
    sudo chown "$(id -u):$(id -g)" "backups/$backup_name"
    chmod 600 "backups/$backup_name"
    sha256sum "backups/$backup_name"

Substitute the current volume/image if you changed them. Copy backups to a private encrypted S3 bucket or another protected off-host location. They contain personal records and password hashes. Keep .env.ec2 separately in encrypted secret storage. EBS snapshots and Caddy certificate-volume backups can supplement this process. Test restores.

### Restore into a new volume

Keep the original volume intact for rollback. Use a new, unused name:

    cd /opt/urjachitra
    docker compose --env-file .env.ec2 -f compose.ec2.yaml stop app
    docker volume create urjachitra_restored_20261210
    docker run --rm --user 0:0 --entrypoint tar --mount type=volume,src=urjachitra_restored_20261210,dst=/data --mount type=bind,src="$PWD/backups",dst=/backup,readonly urjachitra:2026-12-10 -xzf /backup/YOUR_BACKUP.tar.gz -C /data
    docker run --rm --user 0:0 --entrypoint chown --mount type=volume,src=urjachitra_restored_20261210,dst=/data urjachitra:2026-12-10 -R 10001:10001 /data
    nano .env.ec2

Set APP_DATA_VOLUME=urjachitra_restored_20261210, then:

    docker compose --env-file .env.ec2 -f compose.ec2.yaml up -d --force-recreate app
    curl --fail https://YOUR_DOMAIN/api/health

Verify users and ticket history. Restores also restore old profile values/password hashes and potentially unexpired sessions; invalidate sessions if required by your recovery process. If recovery fails, switch to the untouched original volume and recreate the app.

## 12. Optional local-data migration

Skip this to keep cloud data independent. Do not copy a running SQLite file with Explorer.

1. Choose a maintenance window and **pause local writes / stop the local app yourself for the snapshot**.
2. From PowerShell in the local project root:

       python ec2-deployment/deploy/snapshot_local.py --database urjachitra-live.sqlite3 --tickets ticket --contacts customer_details --output ec2-deployment/artifacts/migration-20261210
       tar -czf ec2-deployment/artifacts/urjachitra-migration.tar.gz -C ec2-deployment/artifacts/migration-20261210 .

3. Restart the local app normally. The utility never changes source records; it clears sessions only in the copy so cloud users sign in again.
4. Transfer the sensitive archive over SCP into /opt/urjachitra/backups/.
5. Restore it into a new volume using section 11. Keep cloud DATA_MODE=databricks.

Confirm source paths against local configuration; the current live DB is urjachitra-live.sqlite3. Use a new output directory for every snapshot. Do not import demo storage as live identities.

Local and cloud records diverge after this one-time snapshot; they are not synchronized. Preparing this package performs no migration or local shutdown.

## 13. Updates and rollback

For every release:

1. Build/test a new tag, e.g. urjachitra:2026-12-11.
2. Back up state.
3. Transfer/load the new image, keeping the old image.
4. Change URJACHITRA_IMAGE in .env.ec2.
5. Recreate only the app and verify:

       docker compose --env-file .env.ec2 -f compose.ec2.yaml up -d --no-deps app
       docker compose --env-file .env.ec2 -f compose.ec2.yaml ps
       docker compose --env-file .env.ec2 -f compose.ec2.yaml logs --tail=100 app

Rollback: restore the previous image tag and repeat up. A future schema/format change may need its matching data backup; image rollback does not undo writes.

Secret rotation: edit .env.ec2 and run up -d --force-recreate app. A plain restart does not reload environment settings.

Docker starts at host boot; services use restart: unless-stopped. Check after EC2 reboots. Health checks mark a running process unhealthy but do not automatically restart it; monitor and investigate failures.

## 14. Monitoring and troubleshooting

    cd /opt/urjachitra
    docker compose --env-file .env.ec2 -f compose.ec2.yaml ps
    docker compose --env-file .env.ec2 -f compose.ec2.yaml logs --since=15m --tail=100 app proxy
    docker stats --no-stream
    df -h
    docker system df

| Symptom | Check |
| --- | --- |
| Certificate failure | DNS A record, stale AAAA, ports 80/443, Caddy logs and egress |
| 502 | App health/logs, private networking and /data permissions |
| Permission denied | Data needs UID/GID 10001:10001; use the ownership repair command above |
| Login works, saves fail | Public Host, forwarded HTTPS scheme and proxy address matching FORWARDED_ALLOW_IPS |
| Databricks 401/403 | Current secret, sql scope, warehouse CAN USE, catalog/schema/table permissions |
| Warehouse timeout | DNS/egress, IP allowlist, private routing, warehouse state |
| Old source dates | New readings must be ingested into Databricks; Docker does not generate them |
| Demo login fails | Expected in live mode; provision verified identities |
| Consumer creation: invalid_client / Client authentication failed | Check the EC2 OAuth credentials, recreate the app, run backend.check_databricks, then retry provisioning (section 9.2); no inbound security group change is needed |
| Records disappear | Confirm the same named volume and /data paths |
| SSH failure | Correct key/ec2-user login for Amazon Linux, administrator IP, instance and VPC status |
| Load key: bad permissions | Apply the Windows private-key ACL fix in section 5.1 |
| Cannot type yes at host-key prompt | Connect first using an interactive PowerShell terminal; verify the fingerprint and type the full word yes |
| SCP realpath / path canonicalization failed | Create /opt/urjachitra with ec2-user ownership before uploading (section 6.1) |
| Cannot create .env.ec2: Permission denied | Fix deployment directory ownership and permissions, then create the configuration (section 7) |
| 'compose' is not a docker command / unknown flag: --env-file | Install Compose and, if needed, use ec2-user's plugin directory fallback and diagnostics (section 5.3) |

Logs rotate at three 10 MiB files per service. Add EC2 status alarms, CPU/disk monitoring and HTTPS health alerts. Review dependency/image updates and rebuild/test periodically.

## 15. Validation scope

The supplied OS/architecture output confirms Amazon Linux 2023 x86_64 compatibility. The distribution-specific commands were reviewed, but they have not been executed on your EC2 instance by this assistant.

The image-build record identifies the actual exported image. The Docker validation record covers isolated checks on the packaging machine. It does **not** mean that AWS resources or public HTTPS have been deployed. EC2 provisioning, DNS, certificate issuance and AWS-to-Databricks access still need to be completed and validated in your AWS account.
