# 04 - Install the gateway in a laboratory

For: field technician. Result: the lab's analyzers send their results to the gateway PC,
which forwards them to the lab's Bika site.

Before going to the site, you need from the eLIS administrator:

- the lab's **site address**, e.g. `elis.health.gov.lr/jfk`;
- the **gateway account** `gateway-jfk` and its password (from the password manager);
- the list of the lab's analyzers and how each one is connected
  ([03-lab-setup.md](03-lab-setup.md), step 0, and [instruments.md](instruments.md)).

## 1. The PC

Any PC that stays in the lab can be the gateway. What matters:

| Need | Why |
| --- | --- |
| On **24 hours a day**, sleep and hibernation disabled, restarts by itself after a power cut (BIOS: *Restore on AC power loss = On*) | analyzers send results at any time |
| On a **UPS** | power cuts |
| Wired to the **same network as the analyzers** (switch), with a **fixed IP address** (e.g. `192.168.1.50`) | the analyzers are configured with this address |
| Internet access | to send results to Bika |
| 4 GB RAM, 50 GB disk, 64-bit | Docker |
| One free USB port per **serial** (RS-232) analyzer, with a USB-serial adapter (FTDI chipset recommended) | older analyzers |

**Ubuntu Desktop or Server 22.04/24.04 is recommended.** Windows works for network
analyzers (see the box at the end), but serial analyzers need Linux.

Do not use the PC for other work (no web browsing, no USB keys from patients' relatives):
it carries patient results.

## 2. Install Ubuntu and Docker

Install Ubuntu (user e.g. `elis`, automatic security updates on). Then in a terminal:

```bash
sudo apt update && sudo apt -y upgrade
sudo apt -y install git
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
```

Log out and back in. Check: `docker run --rm hello-world`.

Set the fixed IP: *Settings > Network > Wired > IPv4 > Manual* (address, mask, gateway and
DNS given by the lab's IT person), or ask them to reserve the address on the router (DHCP
reservation). Write the address down: **gateway IP = ...........**

Disable sleep: *Settings > Power > Automatic suspend: Off*.

## 3. Get the gateway files

**With good internet** (the repository is private: use the team's deploy key or account):

```bash
sudo mkdir -p /opt/elis && sudo chown $USER /opt/elis
git clone git@github.com:spbogui/elis-liberia.git /opt/elis
cd /opt/elis/middlewares/senaite-astm
```

**With poor internet**, prepare a USB key at the office:

```bash
# at the office, in middlewares/senaite-astm
docker compose build
docker save senaite-astm-passerelle:2.x | gzip > gateway-image.tar.gz
# copy gateway-image.tar.gz and the whole senaite-astm folder to the USB key
```

and on the lab PC:

```bash
mkdir -p /opt/elis/middlewares && cp -r /media/$USER/<key>/senaite-astm /opt/elis/middlewares/
cd /opt/elis/middlewares/senaite-astm
gunzip -c /media/$USER/<key>/gateway-image.tar.gz | docker load
```

## 4. Configure

```bash
cp .env.example .env
chmod 600 .env
nano .env
```

| Variable | Value | Notes |
| --- | --- | --- |
| `PROTOCOLS` | `astm`, `hl7` or `astm,hl7` | `hl7` only for HL7 analyzers (e.g. PixCell HemoScreen) |
| `SENAITE_SCHEME` | `https` | |
| `SENAITE_HOST` | `elis.health.gov.lr/jfk` | server **and** site id, no `https://`, no trailing `/` |
| `SENAITE_USER` | `gateway-jfk` | |
| `SENAITE_PASSWORD` | the gateway password | type it here only |
| `ASTM_PORT` / `HL7_PORT` | `4010` / `2575` | change only if the analyzer cannot use them |
| `SERIAL_DEVICES` | e.g. `/dev/ttyUSB0:9600` | serial analyzers only, see step 7 |

Leave `SENAITE_HOST` **empty** to run in *capture-only* mode: messages are acknowledged and
saved, nothing is sent to Bika. Use it for a new analyzer that has no interpreter yet
([05-interpreters.md](05-interpreters.md)).

## 5. Start

```bash
docker compose up -d --build      # without --build if you loaded the image from USB
docker compose logs -f            # Ctrl+C to stop watching
```

Good signs in the log: `Demarrage ASTM sur le port 4010` (ASTM start) and no error about
the connection to Bika. At start, the gateway checks it can log in to Bika: if the address
or password is wrong, it stops and Docker restarts it every few seconds. Fix `.env`, then
`docker compose up -d`.

```bash
docker compose ps                 # STATUS must say "healthy"
```

The gateway restarts by itself after a reboot (`restart: unless-stopped`).

Allow the analyzers through the PC firewall if it is enabled:

```bash
sudo ufw allow from 192.168.1.0/24 to any port 4010 proto tcp
sudo ufw allow from 192.168.1.0/24 to any port 2575 proto tcp
```

## 6. Configure each network analyzer

In the analyzer's LIS / host communication settings (often under *Settings > Host* or
*LIS*, sometimes needs the service password from the vendor's engineer):

| Setting | Value |
| --- | --- |
| Host / LIS IP address | the gateway IP (step 2) |
| Port | `4010` (ASTM) or `2575` (HL7) |
| Mode | the analyzer is the **client** (it opens the connection) |
| Protocol | ASTM E1381/E1394 (LIS2-A2), or HL7 v2 (MLLP) |
| Send results | automatically after each run |
| Send QC results | no (they are ignored anyway) |
| Sample ID | read from the **barcode** of the Bika label |

Model-specific notes are in [instruments.md](instruments.md).

## 7. Serial (RS-232) analyzers

1. Plug the USB-serial adapter and the analyzer's serial cable (often a *null-modem* cable).
2. Find the port: `ls /dev/ttyUSB*` (first adapter: `/dev/ttyUSB0`).
3. Read the analyzer's serial settings: speed (9600 is common), 8 data bits, no parity,
   1 stop bit.
4. In `docker-compose.yml`, uncomment `devices:` and list the port:
   ```yaml
       devices:
         - "/dev/ttyUSB0:/dev/ttyUSB0"
   ```
5. In `.env`: `SERIAL_DEVICES=/dev/ttyUSB0:9600` (several: separated by commas).
6. `docker compose up -d`. The log shows `Pont serie /dev/ttyUSB0 (9600 bauds)`.

## 8. Test

**Without an analyzer** (checks that the gateway reaches Bika): send the example message
shipped with the gateway to its own ASTM port:

```bash
docker compose exec passerelle senaite-astm-simulator -p 4010 \
  -i /opt/senaite.astm/src/senaite/astm/tests/data/cobas_c111.txt
docker compose logs --tail 20 passerelle
```

The log must show the message received and an answer **from Bika**. Bika imports nothing
(the example sample does not exist in your site): that is expected. A connection error or
`401` means the address or the account in `.env` is wrong.

**With the analyzer**: follow [03-lab-setup.md](03-lab-setup.md), step 9. In the log you
should see the message received, then the push to Bika.

Every message is saved in the container: list them with

```bash
docker compose exec passerelle ls -l /data/messages/astm /data/messages/hl7
```

## 9. Internet outages

The analyzer always gets its acknowledgement as soon as the gateway has the message, and
the message is always saved on disk. If Bika cannot be reached, the gateway retries
(`PUSH_RETRIES` times every `PUSH_DELAY` seconds: 5 minutes by default), then gives up for
that message. **Nothing is lost**: when internet is back, resend the messages of the
outage period:

```bash
docker compose exec passerelle resend --since 2026-12-10
```

or one file:

```bash
docker compose exec passerelle resend /data/messages/astm/2026-12-10_14:08:56.894136.txt
```

Results already in Bika are not duplicated: Bika ignores a result for an analysis that
already has one.

`OK` means Bika received the message, not that it imported results: Bika still applies
the import rules (sample received, analysis not yet submitted). Check the sample in Bika.

## 10. Hand over

- Write on a label stuck on the PC: *eLIS gateway - do not switch off*, its IP address, and
  the eLIS team's phone number.
- Fill the gateway section of [checklist-new-lab.md](checklist-new-lab.md).

> **Windows PC.** Install *Docker Desktop* (WSL 2 backend), clone or copy the folder, and
> run the same `docker compose` commands in PowerShell. Limits: serial (USB) analyzers do
> not work; Docker Desktop must be set to *start when you sign in* and the PC must log in
> automatically; check Docker Desktop's licence terms for your organization (paid above a
> certain size). Prefer Linux whenever possible.
