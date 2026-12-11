# 06 - Daily use of Bika

For: laboratory staff, and trainers who teach them. Result: a sample goes from the
reception desk to a signed PDF report.

Practise on the **training site** (`https://elis.health.gov.lr/bikalims`), never on a lab's
real site. Ask the eLIS administrator for a training account.

## The life of a sample

```
 Registered ──> Received ──> results entered/imported ──> To be verified ──> Verified ──> Published
 (reception)    (label)       (analyst or analyzer)        (verifier)                     (PDF report)
```

Each step is done by a different role ([03-lab-setup.md](03-lab-setup.md), step 6).

## 1. Log in

Open `https://elis.health.gov.lr/<site>` (e.g. `/jfk`) in Chrome or Firefox and log in with
your own account. Never share an account: Bika records who did what.

## 2. Register a sample (reception)

1. **Samples > Add** (or open the client, then *Add*). Several columns = several samples.
2. Fill: **Client**, **Contact** (who will receive the report), **Sample type**
   (e.g. *Whole blood EDTA*), **Date sampled**, patient details if the form asks.
3. Choose the analyses: pick a **profile** (e.g. *CBC*) or tick analyses one by one.
4. **Save**. Bika gives each sample an ID: `EDTA-0012`.

## 3. Receive and label

1. In the sample list, select the samples physically received and click **Receive**.
2. The labels print (or click **Print stickers**). Stick the label on the tube **straight**,
   barcode along the tube, so the analyzer's reader can scan it.

A sample that is only registered (not received) **cannot** get results, from an analyzer or
by hand.

## 4. Run the analyzer

Load the tube. The analyzer reads the barcode. If it cannot, type the sample ID **exactly**
as on the label (`EDTA-0012`, with the dash and the zeros).

Within about a minute of the end of the run, the results appear in the sample, with the
status *To be verified*. Nothing else to do.

If the results do not arrive after 5 minutes, check in this order:

1. Is the sample **received** in Bika?
2. Was the ID on the analyzer exactly the Bika ID?
3. Does the sample have those analyses (e.g. a CBC profile for a CBC run)?
4. Is the analysis already submitted? (Bika never overwrites a result.)
5. Otherwise call the eLIS administrator: they will check the gateway
   ([07-operations.md](07-operations.md#a-result-does-not-arrive-in-bika)).

Do not re-type results that the analyzer will send: wait, or ask.

## 5. Enter manual results

For tests without an analyzer link (microscopy, rapid tests...):

1. Open the sample (or a **worksheet** grouping several samples).
2. Type each result in its cell. For a result below or above the detection limit, type
   `<0.5` or `>500`.
3. Tick the rows and click **Submit**.

## 6. Verify (verifier)

1. **Samples**, filter *To be verified*, open the sample.
2. Check every result against the analyzer's flags and the clinical context. Out-of-range
   values are highlighted.
3. Tick the results and click **Verify**. You cannot verify a result you submitted yourself.
4. A doubtful result: **Retest** (a new analysis is added; the old one is kept) or
   **Retract**. Write the reason in the remarks.

## 7. Publish the report

1. **Samples**, filter *Verified*, tick the samples, click **Publish**.
2. The report preview opens. Check the header, the patient, the units.
3. Click **Save** to create the PDF. If an error appears, click the preview button again
   before *Save*: the preview must be fresh.
4. In the **Reports** list, the report can be downloaded, printed, or sent by e-mail to the
   client contact (**Publish** / **Email**).

## 8. Reject a sample

If a sample is unusable (hemolysed, insufficient, unidentified): open it, **Reject**, choose
the reason. The client sees the rejection; nothing is analysed.

## 9. Find a sample

The search box at the top of the sample list takes a sample ID, a client name or a patient
name. Use the status filters (*Received*, *To be verified*, *Published*...).

## Training exercise (1 hour)

On the training site, each trainee:

1. registers 3 samples for client *Training* (2 EDTA with *CBC*, 1 serum with
   *Electrolytes*);
2. receives them and prints the labels;
3. enters manual results for the serum sample (`NA` 140, `K` <2.0, `CL` 102) and submits;
4. swaps with a colleague and verifies the colleague's results;
5. publishes one report and opens the PDF;
6. rejects one EDTA sample with the reason *Hemolysed sample*.

The trainer then shows, on a real analyzer in the lab, a result arriving by itself.
