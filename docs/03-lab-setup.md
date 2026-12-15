# 03 - Configure a laboratory in Bika

For: eLIS administrator. Result: the laboratory has its own Bika site, with its staff,
analyses, clients and gateway account, and a first instrument result has been imported.

Count half a day per laboratory. Do the steps **in order**: later steps use what earlier
steps created. Tick them off in [checklist-new-lab.md](checklist-new-lab.md).

Throughout this page, the example lab is **JFK Medical Center**, site id `jfk`, on the server
`elis.health.gov.lr`. Replace with your own values.

## 0. Collect the information first

Before touching Bika, get from the laboratory manager:

- [ ] Official lab name, postal address, phone, e-mail (printed on every report).
- [ ] Lab logo (PNG), if the reports should carry it.
- [ ] The list of staff who will use Bika: name, e-mail, phone, job, and role
      (see the role table in step 6).
- [ ] The head of each department (Chemistry, Hematology, Microbiology...).
- [ ] The analyses the lab performs, and on which analyzer.
- [ ] The analyzers: make, model, connection (network cable or serial cable).
      Check each one is in [instruments.md](instruments.md).
- [ ] The "clients": wards, clinics and health facilities that send samples.

Choose the **site id**: short, lowercase letters only, never changed afterwards, because
it is part of every address and of the gateway configuration (`jfk`, `jfd`, `redemption`).

## 1. Create the site

Only the system administrator can do this (Zope `admin` account).

1. Open the SSH tunnel to the server ([02-online-server.md](02-online-server.md), step 8).
2. In your browser open `http://localhost:8081/@@senaite-addsite` and log in as `admin`.
3. Fill the form:
   - **Path identifier**: the site id, e.g. `jfk`.
   - **Title**: the lab name, e.g. `JFK Medical Center`.
   - **Language**: English. **Timezone**: `Africa/Monrovia`.
   - **Add-ons**: tick **exactly** these (the same as the training site):
     `senaite.lims`, `senaite.instruments`, `bika.ui`, `bika.coa`, `bika.extras`,
     `bika.reports`, `senaite.crms`, `senaite.storage`, `senaite.receivedemail`,
     `senaite.lis2a`.
     `senaite.lis2a` is mandatory: without it the site cannot receive instrument results.
   - Then, once the site exists: Site Setup > Add-ons > **eLIS Liberia analyzers** > Install
     (the liberia.lis add-on: interpreters and import log), and in Site Setup >
     **eLIS analyzers**, set the lab code and untick the analyzers the lab does not have.
4. Click **Create SENAITE Site** and wait (5 to 10 minutes, do not reload the page).
5. Check `https://elis.health.gov.lr/jfk` opens the Bika login page.

From now on, work at `https://elis.health.gov.lr/jfk` (no tunnel needed), logged in as
`admin` until you have created the lab's own administrator in step 6.

## 2. Laboratory details (report header)

**Site setup** (gear icon) **> Laboratory**, or `https://elis.health.gov.lr/jfk/bika_setup/laboratory`.

- Name, phone, e-mail, physical and postal address.
- Accreditation fields, only if the lab is accredited.
- Save, then check the header of a test report later (step 9).

## 3. General settings

**Site setup > Setup** (`/jfk/bika_setup/edit`). Go through the tabs; the settings that
matter for the project:

| Setting | Value | Why |
| --- | --- | --- |
| Allow self-verification of results | **off** | the person who enters or receives a result is not the one who verifies it |
| Number of required verifications | 1 | |
| Sample rejection workflow | **on**, with reasons such as *Hemolysed sample*, *Insufficient volume*, *Unidentified sample* | |
| Default sample retention / lifetime | lab policy | |
| Auto-print labels | *on receive* | the label with the barcode is needed by the analyzers |

Leave the sample ID format at its default (`<prefix>-<number>`, e.g. `EDTA-0012`):
analyzers read this ID from the barcode.

## 4. Departments, categories, sample types and analyses

### 4a. Import the standard set (recommended)

The file [`reference/elis-setup-data.xlsx`](https://github.com/HISP-Cotedivoire/liberia.lis/raw/main/reference/elis-setup-data.xlsx)
already contains, with the **standard keywords**:

- 3 departments (Chemistry, Hematology, Microbiology) and 3 analysis categories;
- 4 sample types: Serum `SER`, Whole blood EDTA `EDTA`, Sputum `SPU`, Urine `URI`;
- the 41 standard analyses listed in [instruments.md](instruments.md#standard-analyses).

1. If the lab needs more sample types or analyses, add rows in the matching sheets of a
   **copy** of the file. Use the standard keyword of [instruments.md](instruments.md) for
   anything an analyzer sends; invent a keyword only for manual analyses
   (letters, digits, `_` and `-` only).
2. Go to `https://elis.health.gov.lr/jfk/import`, section **Load setup data**,
   choose the file, and click **Submit**. Wait for the page to come back (1 to 3 minutes).
3. Check **Site setup > Analysis Services**: the analyses are there, with their keywords.

> **Import only once.** The import always creates new items: importing the same file twice
> creates every analysis twice. To add items later, use a file that contains **only the new
> rows**, or create them by hand (4b).

### 4b. By hand (a few items)

- **Departments**: Site setup > Departments > Add.
- **Analysis categories**: Site setup > Analysis Categories > Add (choose the department).
- **Sample types**: Site setup > Sample Types > Add: title, **prefix** (2 to 5 capital
  letters, becomes the start of the sample ID), retention period, minimum volume.
- **Analysis services**: Site setup > Analysis Services > Add:
  - **Keyword**: the standard keyword, **exactly** (`WBC`, not `wbc` or `GB`). This is the
    only link between the analyzer and Bika.
  - Title, unit, precision (decimals), category.
  - Tab *Method*: leave *Instrument assignment is not required* / manual entry allowed.

### 4c. Remove what the lab does not do

Do not delete an analysis: open it and **deactivate** it (list view, select, *Deactivate*).
It disappears from registration forms and can be reactivated later.

### 4d. Department heads

Once the staff exist (step 6), open each department and set its **Manager**: their name
appears on the reports of that department.

## 5. Analysis profiles (faster registration)

A profile is a named group of analyses chosen in one click at registration.
**Site setup > Analysis Profiles > Add**, for example:

| Profile | Analyses |
| --- | --- |
| CBC (Sysmex XN) | WBC, RBC, HGB, HCT, MCV, MCH, MCHC, PLT, RDW_CV, RDW_SD, MPV, PDW, PLCR, PCT, NEUT/LYMPH/MONO/EO/BASO/IG/NRBC `_PCT` and `_ABS` |
| CBC 3-part (XP / XQ) | WBC, RBC, HGB, HCT, MCV, MCH, MCHC, PLT, LYMPH_PCT, MXD_PCT, NEUT_PCT, LYMPH_ABS, MXD_ABS, NEUT_ABS, RDW_CV, RDW_SD, PDW, MPV, PLCR |
| Electrolytes | NA, K, CL |
| GeneXpert MTB/RIF | MTB, RIF |

Match each profile to what the lab's analyzer actually reports
([instruments.md](instruments.md)): an analysis that the analyzer never sends stays empty
and blocks the report.

## 6. Staff and their accounts

Roles in Bika come from **groups**:

| Group | Typical person | Can |
| --- | --- | --- |
| `LabManagers` | lab manager, eLIS administrator of the lab | everything in the site, including setup and users |
| `LabClerks` | reception | register and receive samples, print labels |
| `Analysts` | technician | enter and submit results, worksheets |
| `Verifiers` | senior technician, biologist | verify results |
| `Publishers` | lab manager, secretary | publish and e-mail reports |

A person can be in several groups (a senior technician is often `Analysts` + `Verifiers`).

For each staff member:

1. **Site setup > Lab Contacts > Add**: name, e-mail, phone, job title, department. Save.
2. In the contact, tab **Login details**: *Create a new user*, user name (e.g. `jdoe`),
   e-mail, and the **groups**. Let the person set their own password with *Forgot password*
   if e-mail sending is configured; otherwise give a temporary password in person and ask
   them to change it at first login (*Preferences > Password*).

Create the lab's own administrator (`LabManagers`) first, then stop using `admin` for this
site.

## 7. The gateway account

The gateway logs in to the site with its own account, limited to this site.

1. **Site setup > Users and Groups** (`/jfk/@@usergroup-userprefs`) > **Add new user**.
2. User name `gateway-jfk`, e-mail of the eLIS team, and a **long random password**
   (generate it with the password manager, at least 20 characters).
3. Group: **Analysts** only.
4. Write the password directly into the gateway's `.env` during installation
   ([04-gateway-install.md](04-gateway-install.md)) and into the team's password manager.
   Never send it by SMS, WhatsApp or e-mail.

No lab contact is needed for this account.

## 8. Clients

Samples always belong to a **client**: a ward, a clinic, or another health facility.

1. **Clients > Add**: name, client ID (short code), phone, address.
2. In the client, **Contacts > Add**: the doctor or nurse who will receive the reports
   (e-mail, if reports are e-mailed).

## 9. Test from end to end

Do this with the gateway installed ([04-gateway-install.md](04-gateway-install.md)).

1. Register a sample for a test client with an analysis profile of one analyzer,
   for example `CBC` on `Whole blood EDTA`. **Receive** it and note its ID (`EDTA-0001`).
2. Run a sample (a control material or a leftover tube, per lab policy) on the analyzer,
   entering `EDTA-0001` as the sample ID (or scanning the label).
3. Within a minute, the results appear in the sample, status *To be verified*.
4. Log in as a verifier, verify, then publish: check the PDF header, units and signatures.
5. If nothing arrives, follow [07-operations.md](07-operations.md#a-result-does-not-arrive-in-bika).

When this works for **each analyzer** of the lab, the lab can start.
