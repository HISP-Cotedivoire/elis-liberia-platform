# Deployment checklist for a new laboratory

Copy this list into the lab's ticket or folder and tick each line. Detailed steps:
[03-lab-setup.md](03-lab-setup.md) (Bika) and [04-gateway-install.md](04-gateway-install.md)
(gateway).

Lab: ______________________  Site id: ________  Dates: ____________

## Before the visit (office)

- [ ] Lab information collected (name, address, phone, e-mail, logo, staff, departments, clients)
- [ ] Analyzer list with make, model, connection type; all in [instruments.md](instruments.md),
      or capture planned for the missing ones
- [ ] Site created on the server (`/<site id>`), with `senaite.lis2a` ticked
- [ ] Laboratory details and general settings filled
- [ ] Standard analyses imported (once), unused analyses deactivated
- [ ] Analysis profiles created for each analyzer
- [ ] Staff accounts created with the right groups; lab administrator (`LabManagers`) created
- [ ] Department managers set
- [ ] Clients and client contacts created
- [ ] Gateway account `gateway-<site id>` (group `Analysts`) created, password in the password manager
- [ ] Gateway image on a USB key if the lab's internet is poor
- [ ] USB-serial adapters and null-modem cables for serial analyzers

## At the lab

- [ ] Gateway PC: Ubuntu, Docker, fixed IP ______________, sleep disabled, on UPS,
      restarts after power loss
- [ ] Gateway `.env` filled, `docker compose ps` says *healthy*
- [ ] Each analyzer configured (host IP, port, ASTM/HL7, automatic sending, barcode reading)
- [ ] Labels print and the analyzers read them
- [ ] End-to-end test passed for **each** analyzer (sample received, result imported, verified, PDF published)
- [ ] Label on the gateway PC (*do not switch off*, IP, team phone number)

## Training

- [ ] Reception staff: register, receive, labels, reject
- [ ] Analysts: analyzer workflow, manual results, what to do when a result does not arrive
- [ ] Verifiers: verify, retest, retract
- [ ] Publishers: publish and e-mail reports
- [ ] Lab administrator: users, analyses, profiles, clients

## After go-live

- [ ] First week: daily check of the gateway log and of samples stuck in *Received*
- [ ] Backup includes the new site (it does automatically: one database for all sites)
- [ ] Captured messages of any new analyzer sent to the eLIS administrator
