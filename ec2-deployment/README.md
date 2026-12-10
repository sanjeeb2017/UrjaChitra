# EC2 deployment package

This folder contains the complete prebuilt deployment package. It can be copied independently of the local application.

**Your confirmed EC2 platform:** Amazon Linux 2023, x86_64. Use `ec2-user`; Docker installation uses `dnf`, and Compose is installed separately. The supplied image is compatible without rebuilding.

Start with [deployment.md](deployment.md) for all EC2, Docker, HTTPS, Databricks, account, backup and rollback steps.

- **Image:** `artifacts/urjachitra-2026-12-10-linux-amd64.tar.gz`
- **Compose:** `compose.ec2.yaml`
- **Configuration template:** `deploy/.env.ec2.example`
- **HTTPS proxy:** `deploy/Caddyfile`
- **Validation and image metadata:** `artifacts/`

On EC2, use this folder as the working directory. Copy the environment template to `.env.ec2`, supply the server-specific settings and load the image as described in the guide. No application source is required to deploy the prebuilt archive.

To rebuild, run from the parent application repository:

```powershell
docker buildx build --platform linux/amd64 --load -f ec2-deployment/Dockerfile -t urjachitra:2026-12-10 .
```

`Dockerfile.dockerignore` applies to that root build context and excludes local secrets and customer records. Re-export an archive after rebuilding; the supplied archive represents the previously validated release. The local app and its data remain separate.
