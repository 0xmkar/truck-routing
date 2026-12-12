# Host on one EC2 instance

The public site is `docker-compose.prod.yml`. Nginx serves the built page on port 80 and forwards `/api/` and `/health/` to Django. Postgres stays on the private Docker network.

`backend/docker-compose.yml` is only for local API development. Do not use it for this.

## 1. Instance

- Ubuntu 24.04, `t3.micro` or larger.
- Security group: SSH (22) from your IP, HTTP (80) from anywhere. Leave 8000 and 5432 closed.
- Attach an Elastic IP so the address survives a reboot.

## 2. Docker

```bash
sudo apt update
sudo apt install -y docker.io docker-compose-v2 git
sudo usermod -aG docker "$USER"
```

Log out and back in so the `docker` group applies.

## 3. App

```bash
git clone <your-repo-url> truck-assessment
cd truck-assessment
cp deploy/.env.example deploy/.env
```

Edit `deploy/.env`:

- `PUBLIC_HOST` is the Elastic IP, with no `http://`.
- `PUBLIC_ORIGIN` is `http://` plus that same IP.
- `SECRET_KEY` and `POSTGRES_PASSWORD` are long random strings. Letters and numbers only for the password. `SECRET_KEY` must not start with `django-insecure`.
- `HERE_API_KEY` and `MAPTILER_KEY` are your keys.

```bash
openssl rand -hex 32
```

Generate a fresh value for each secret.

## 4. Start

```bash
docker compose --env-file deploy/.env -f docker-compose.prod.yml up -d --build
```

The first build takes a few minutes. Then open `http://<elastic-ip>`.

`http://<elastic-ip>/health/` should return `{"status": "ok", "service": "truck-routing-api"}`.

The MapTiler key is baked into the page at build time. After changing `MAPTILER_KEY` or `PUBLIC_ORIGIN`, run the same `up -d --build` command again.

## 5. If the small instance runs out of memory

Set `WEB_CONCURRENCY=1` in `deploy/.env` and start again.
