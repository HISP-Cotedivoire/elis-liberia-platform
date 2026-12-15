# 02 - Install the online server

For: system administrator, for a single server (pilot, a few labs). For 30 labs and more on
Kubernetes, follow [08-kubernetes.md](08-kubernetes.md) instead.

Result: Bika LIMS running at `https://<your-domain>`, ready to
receive one site per laboratory.

The hosting provider is not fixed yet. This guide works on any **Ubuntu Server 22.04 or
24.04** machine reachable from the internet: a cloud VPS or a server in a national data
centre.

## 1. Choose the machine

| Item | Minimum | Recommended (5 to 10 labs) |
| --- | --- | --- |
| CPU | 2 vCPU | 4 vCPU |
| RAM | 4 GB | 8 GB |
| Disk | 40 GB SSD | 100 GB SSD + separate backup storage |
| Network | public IPv4, ports 80 and 443 open | same |

You also need a **domain name** (for example `elis.health.gov.lr`) with a DNS `A` record
pointing to the server's public IP. HTTPS certificates are issued automatically once the
DNS record works.

## 2. Prepare Ubuntu

Log in with SSH as a user with `sudo` rights, then:

```bash
sudo apt update && sudo apt -y upgrade
sudo apt -y install git ufw
sudo timedatectl set-timezone Africa/Monrovia
```

Firewall: only SSH and HTTPS are reachable from outside. Bika's own ports (8081, 8082)
stay closed.

```bash
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
```

Install Docker (official repository):

```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
```

Log out and back in, then check: `docker run --rm hello-world`.

## 3. Get the code

The repository is private: ask the team lead to add your GitHub account, or create a
read-only *deploy key* for the server.

```bash
sudo mkdir -p /opt/elis && sudo chown $USER /opt/elis
git clone git@github.com:spbogui/elis-liberia.git /opt/elis
cd /opt/elis/bika-lims/docker
```

## 4. Set the admin password

```bash
cp .env.example .env
nano .env        # BIKA_ADMIN_PASSWORD=<a long random password>
chmod 600 .env
mkdir -p data
```

Store this password in the team's password manager. It is the Zope `admin` account, which
can create and delete whole sites: do not use it for daily work.

## 5. Bind Bika to the local machine only

In `docker-compose.yml`, change the two `ports` lines so that Bika only listens on the
server itself (the reverse proxy will be the only way in):

```yaml
  instance1:
    ports:
      - "127.0.0.1:8081:8080"
  instance2:
    ports:
      - "127.0.0.1:8082:8080"
```

## 6. Start

Nothing to build: the server runs the official `bikalims/bikalims` image. At each start the
instances fetch the add-ons from GitHub (`senaite.lis2a`, and `liberia.lis` at the tag
`LIBERIA_LIS_REV` of `.env`, `v2.2.0` by default), so the server needs access to
`github.com`. Count about 10 minutes; the first start also creates a default site called
`bikalims`. Keep this site as the **training site**.

```bash
set -a; . ./.env; set +a
docker compose up -d
docker compose ps          # wait until instance1 shows "healthy"
```

Then install the project add-on in the training site: Site Setup > Add-ons >
**eLIS Liberia analyzers** > Install.

Check from the server:

```bash
curl -s http://127.0.0.1:8081/bikalims/@@API/senaite/v1/version
```

Prepare the training site like a lab: import the standard analyses into it
([03-lab-setup.md](03-lab-setup.md), step 4a, at `https://<your-domain>/bikalims/import`
once HTTPS works) and create a client called *Training*.

Every restart of the containers re-runs Bika's configuration step (buildout): count up to
10 minutes before the instances answer again. Plan restarts outside working hours.

## 7. HTTPS with Caddy

Caddy is a web server that gets and renews HTTPS certificates by itself.

```bash
sudo apt -y install caddy
sudo nano /etc/caddy/Caddyfile
```

Replace the file content with (change the domain):

```caddy
elis.health.gov.lr {
	encode gzip

	# Bika (Zope) must know its public address: this rewrite tells it
	# "you are https://elis.health.gov.lr, at the root".
	rewrite * /VirtualHostBase/https/{host}:443/VirtualHostRoot{uri}

	reverse_proxy 127.0.0.1:8081 127.0.0.1:8082 {
		lb_policy round_robin
		health_uri /bikalims/@@API/senaite/v1/version
		health_interval 30s
	}

	request_body {
		max_size 50MB
	}
}
```

```bash
sudo systemctl reload caddy
```

Open `https://elis.health.gov.lr/bikalims` in a browser: the Bika login page must appear,
with a valid padlock. If not, check `sudo journalctl -u caddy -n 50` (usually: the DNS
record does not point to the server yet, or port 80/443 is closed).

## 8. Reach the administration screens safely

Creating a site uses the Zope administration screens, which should not be used over the
internet. Use an SSH tunnel from your own computer:

```bash
ssh -L 8081:127.0.0.1:8081 <user>@elis.health.gov.lr
```

While this SSH session is open, `http://localhost:8081/` on **your** computer reaches the
server's Bika directly. This is how you create lab sites ([03-lab-setup.md](03-lab-setup.md),
step 1).

## 9. Set up backups now

Do not wait for the first lab: follow [07-operations.md](07-operations.md#backups) before
any real data is entered.

## Updating the server later

See [07-operations.md](07-operations.md#update-the-liberialis-add-on) (new interpreters, fixes).
