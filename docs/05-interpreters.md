# 05 - Add or update an instrument interpreter

For: eLIS administrator or developer. Result: a new analyzer model sends its results into
Bika, in **every** lab, after one new version of the liberia.lis add-on.

An **interpreter** is a JSON file that tells Bika how to read one analyzer family's
messages: how to recognise the model, where the sample ID is, where the test code and the
result are, and which standard keyword each test code becomes. Interpreters are per
**model**, never per lab: do not put a lab name or a serial number in them.

| Protocol | Folder (in the [liberia.lis](https://github.com/HISP-Cotedivoire/liberia.lis) repository) | Read by |
| --- | --- | --- |
| ASTM (LIS2-A2) | `src/liberia_lis/interpreters/` | senaite.lis2a |
| HL7 v2 | `src/liberia_lis/hl7_interpreters/` | the project's HL7 import |

Existing interpreters: [instruments.md](instruments.md).

## Before you start

- Is the model already covered? Check [instruments.md](instruments.md): a new model of a
  known family (e.g. Sysmex XN-450) often only needs its name added to `selection_criteria`.
- Get the analyzer's **LIS / host interface manual** from the vendor. It lists the test
  codes and the message layout.
- You need, on your own computer: `git`, `python3` (no other package), and a clone of
  the add-on: `git clone https://github.com/HISP-Cotedivoire/liberia.lis.git`.

## Step 1. Capture real messages

Messages from the real analyzer are the only reliable source.

1. On the lab's gateway, the analyzer is connected as in
   [04-gateway-install.md](04-gateway-install.md). The gateway can stay in normal mode:
   Bika refuses messages it has no interpreter for, but the gateway **keeps a copy**.
   (On a test bench, leave `SENAITE_HOST` empty: capture-only mode.)
2. Run, on the analyzer:
   - a patient-like sample with a sample ID typed on the analyzer (e.g. `TEST-0001`);
   - if possible, a sample with an abnormal result, and one with a flag or a "<" value;
   - a **quality control** run, so that the interpreter can be checked to ignore it.
3. Copy the messages to your computer:
   ```bash
   docker compose exec passerelle ls -l /data/messages/astm
   docker cp passerelle-automates:/data/messages/astm/2026-12-10_14:08:56.894136.txt ./capture-xyz.txt
   ```
   (HL7: `/data/messages/hl7/*.hl7`.)

Messages contain patient data: keep them on the team's encrypted storage, and replace the
patient name and ID with fake values before adding them to the repository (step 6).

## Step 2. Inspect

From your clone of `liberia.lis`:

```bash
python3 outils/interpreteur.py inspecter capture-xyz.txt
```

It prints every value with its position:

```
ASTM : H.[4, 2] = 'c111'      -> field 4, component 2 (counted from 0)
HL7  : OBX-3.1 = 'WBC'        -> field 3, component 1 (counted from 1)
```

Find: the model name (header `H` or `MSH`), the sample ID, the test code, the result, the
result status, and what tells a QC run apart (often `H.ProcessingID = Q`).

## Step 3. Generate a draft

```bash
python3 outils/interpreteur.py generer capture-xyz.txt --id Maker_Model -o draft.json
```

The draft already has the selection criteria, the positions of the sample ID and test code,
the accepted statuses, and a `keyword_map` for the codes that are already standard keywords
or common aliases (`reference/instrument_codes.json`). The tool prints what is left to check.

Finish it by hand:

- **`_codes_a_associer`** ("codes to map"): for each analyzer code, write the standard
  keyword, e.g. `"413": "ALB"`, move the line into `keyword_map`, then delete
  `_codes_a_associer`. A code missing from `keyword_map` is ignored.
  Take keywords from [instruments.md](instruments.md#standard-analyses). If the analysis is
  new for the project, add it to `reference/analyses.json` first (step 5).
- **`selection_criteria`**: keep only what identifies the **model** (e.g.
  `"H.SenderName": ["XN-550", "XN-450"]`), never a serial number or a hospital name.
- **QC**: add a criterion that excludes QC runs, e.g. `"H.ProcessingID": "P"`.
- Code in another place: rerun with `--code 2,4` (ASTM) or `--code OBX-4.1` (HL7).
- **Never guess a code.** Roche analyzers, for instance, send application numbers (`685/`):
  read the mapping on the analyzer's application screen.

The format, with a real example (Beckman DxH 500):

```json
{
  "id": "Beckman_DxH500",
  "_comment": "Beckman Coulter DxH 500/520/560. QC runs (H.ProcessingID = Q) ignored.",
  "extends": "LIS2-A2",
  "selection_criteria": { "H.SenderName": "DxH 500", "H.ProcessingID": "P" },
  "result_criteria":   { "R.ResultStatus": [""] },
  "mappings": {
    "id": ["O.SpecimenID"],
    "keyword": ["R.TestCode"],
    "result": "R.Measurement",
    "capture_date": "R.DateTimeCompleted_DxH"
  },
  "keyword_map": { "WBC": "WBC", "NE": "NEUT_PCT", "NE#": "NEUT_ABS" },
  "keep_unmapped_keywords": false,
  "R": { "TestCode": [2, 3], "DateTimeCompleted_DxH": [13, 0] }
}
```

- `selection_criteria`: header fields that must match (a list means "any of").
- `result_criteria`: result fields that must match (here: final results only).
- `mappings`: where to read each value; custom names are declared with their position at
  the bottom (`"R": {"TestCode": [field, component]}`).
- Keys starting with `_` are comments.

HL7 interpreters use the same ideas with `SEGMENT-field.component` paths: see
`src/liberia_lis/hl7_interpreters/LISEZMOI.txt` and `pixcell_hemoscreen.json`.

## Step 4. Test offline

```bash
python3 outils/interpreteur.py tester capture-xyz.txt --interprete draft.json
```

For each result: sample ID, code, standard keyword, value, date, and what is ignored.
Check the QC message gives **no** result.

Then copy the file into the folder and test **all** captured messages against **all**
interpreters, to be sure the new one does not catch other analyzers' messages:

```bash
cp draft.json src/liberia_lis/interpreters/maker_model.json
python3 outils/interpreteur.py tester capture-xyz.txt          # must pick maker_model
for t in tests/test_*.py; do python3 $t || break; done          # all must say OK
```

## Step 5. New analysis? Update the reference

If the analyzer measures something that has no standard keyword yet:

1. Add it to `reference/analyses.json` (keyword, English title, unit, precision,
   category, sample type) and, if useful, its usual codes to `reference/instrument_codes.json`.
2. Tell every lab administrator to create the analysis **with that keyword** in their site
   (Site setup > Analysis Services > Add), and update `reference/elis-setup-data.xlsx`
   for future labs.

## Step 6. Add a test and commit

1. Put an anonymised capture in `tests/data/` (e.g. `tests/data/maker_model.txt`).
2. Add the expected count to `ATTENDUS` in `tests/test_outil_interpreteur.py`
   (file name, interpreter id, number of results).
3. Add a line to [instruments.md](instruments.md).
4. Run the tests, then commit on a branch and open a pull request:
   ```bash
   git checkout -b interpreter-maker-model
   git add -A && git commit -m "Interpreter: Maker Model"
   git push -u origin interpreter-maker-model
   ```
   (in the liberia.lis repository)
   Another team member reviews it (keyword mapping especially) before merging.

## Step 7. Deploy

Interpreters are in the liberia.lis add-on: after the merge, the lead developer tags a new
version (README of liberia.lis, *New version*), then the server is pointed at that tag:
[07-operations.md](07-operations.md#update-the-liberialis-add-on). The gateways do **not**
change.

A new interpreter is **not** ticked automatically in the sites: in each lab that has the
analyzer, tick it in Site Setup > **eLIS analyzers**.

Then, in the lab: resend the messages captured in step 1 (they were refused before)
once the matching samples exist and are received:

```bash
docker compose exec passerelle resend /data/messages/astm/<file>.txt
```

and run a real sample from end to end ([03-lab-setup.md](03-lab-setup.md), step 9).

## When it is not ASTM or HL7

Some analyzers (e.g. bioMérieux mini VIDAS, Arkray SPOTCHEM EL in text mode) use their own
format. The `inspecter` command says so. These need a converter program: plan it as
development work with the lead developer.
