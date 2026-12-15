# 01 - Architecture and concepts

Read this page before any other: the rest of the documentation assumes these words.

## The pieces

| Piece | Where it runs | What it does |
| --- | --- | --- |
| **Bika LIMS** | online server (Docker) | the LIMS: samples, analyses, verification, reports. Staff use it in a web browser. |
| **Bika site** | inside Bika | one per laboratory, at its own address: `https://<server>/jfk`, `https://<server>/jfd`... Each site has its own users, analyses, clients and samples. |
| **ZEO** | online server | the database shared by all sites (`bika-lims/docker/data/`). |
| **Instances** | online server | the Bika web processes (`instance1`, `instance2`); both serve all sites. |
| **Gateway** (`passerelle-automates`) | one PC in each laboratory | listens for the analyzers, keeps a copy of every message, and pushes results to the lab's Bika site. |
| **Interpreter** | in the liberia.lis add-on | a JSON file that tells Bika how to read the messages of one instrument family (where the sample ID, the test code and the result are). |

## How a result travels

1. The lab registers and **receives** a sample in Bika. Bika prints a barcode label with the
   sample ID, for example `EDTA-0012`.
2. The analyst puts the tube in the analyzer. The analyzer reads the barcode (or the analyst
   types the sample ID on the analyzer). **The ID on the analyzer must be exactly the Bika
   sample ID.**
3. When the run finishes, the analyzer sends the result message (ASTM or HL7) over the lab
   network to the gateway PC.
4. The gateway acknowledges the message to the analyzer, saves a copy on disk, and sends it
   over HTTPS to the lab's Bika site with the lab's gateway account.
5. Bika picks the interpreter that matches the message (by instrument model), reads each
   result, translates the instrument test code into a **standard keyword** (`WBC`, `HGB`,
   `NA`...), finds the sample and the analysis with that keyword, and saves the result.
6. The result appears in Bika as *submitted*, waiting for **verification** by another
   authorized user. After verification, the report can be **published** (PDF).

## The rules that make import work

A result is imported only if **all** of these are true:

- an interpreter exists for that instrument model (see [instruments.md](instruments.md));
- the sample ID sent by the analyzer exists in the lab's Bika site;
- the sample is **received** (not just registered);
- the sample has an analysis whose **keyword** is the standard keyword of that test, and
  that analysis has no submitted result yet.

Everything else is ignored by Bika (and kept in the gateway archive, so it can be resent
later). Quality control runs are ignored on purpose.

## Standard keywords

All laboratories use the same analysis keywords, listed in
[`reference/analyses.json`](https://github.com/HISP-Cotedivoire/liberia.lis/blob/main/reference/analyses.json).
The interpreters translate each instrument's codes into these keywords, so one interpreter
works in every lab. A lab may change the **title**, unit, price or category of an analysis,
but **never its keyword**.

Examples: `WBC`, `HGB`, `PLT`, `NEUT_PCT` (neutrophils %), `NEUT_ABS` (neutrophils #),
`NA`, `K`, `CL`, `HBA1C`, `MTB`, `RIF`.

## One add-on for all sites

- Bika runs from the **official image** (`bikalims/bikalims`), never modified. The project's
  code is the **liberia.lis add-on** (https://github.com/HISP-Cotedivoire/liberia.lis): all interpreters, the HL7
  import and the fixes. It is installed in each lab site (Site Setup > Add-ons), and each
  site ticks the analyzers it has ([09-installable-addon.md](09-installable-addon.md)).
- Adding an instrument means: add a JSON file to liberia.lis, tag a new version, point the
  server at that tag and restart. All labs get it at once.
- The **gateway image** (`senaite-astm-passerelle`) is identical in every lab. What differs
  is its `.env` file: the address of the lab's Bika site and the lab's gateway account.

## Accounts

| Account | Where | Used by |
| --- | --- | --- |
| Zope `admin` | whole server | system administrator only: creates sites. Password in the server's `.env`. |
| Site administrator (`LabManagers` group) | one site | eLIS administrator of that lab. |
| Staff accounts (`Analysts`, `LabClerks`, `Verifiers`...) | one site | lab staff. |
| `gateway-<site>` (`Analysts` group) | one site | the gateway of that lab only. Cannot see other sites. |

Users of one site cannot log into another site: each Bika site has its own user list.
