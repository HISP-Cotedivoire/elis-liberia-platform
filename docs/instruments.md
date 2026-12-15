# Supported instruments

All interpreters are in the [liberia.lis](https://github.com/HISP-Cotedivoire/liberia.lis) add-on, so every lab can use every analyzer below (once ticked in Site Setup > *eLIS analyzers*). Status:

- **tested**: checked with real messages from that model, end to end into Bika;
- **from manual**: written from the vendor's interface manual, to confirm with the first
  real message ([05-interpreters.md](05-interpreters.md), step 1);
- **partial**: works, but some test codes are not mapped yet.

| Family / models | Protocol | File | Analyses (standard keywords) | Status |
| --- | --- | --- | --- | --- |
| Sysmex XN-550, XN-1000 (header `XN-10`), XP-100 | ASTM | `sysmex.json` | full CBC with 5-part differential (XN) or 3-part (XP), IG and NRBC on XN | tested |
| Sysmex XN-350, XN-450, XN-2000 (`XN-20`), XP-300, XQ-320 | ASTM | `sysmex.json` | same | from manual / same format |
| Beckman Coulter DxH 500, 520, 560 | ASTM | `beckman_dxh500.json` | CBC, 5-part differential, NRBC | from manual (messages from the manual were imported end to end) |
| Horiba ABX Pentra (XL 80, XLR, 60...) | ASTM | `horiba_pentra.json` | CBC, differential | tested (Pentra XLR) |
| Horiba Yumizen H500, H550 | ASTM | `horiba_yumizen.json` | CBC, differential | tested (H500) |
| PixCell HemoScreen | HL7 | `pixcell_hemoscreen.json` | CBC, 5-part differential (20 parameters) | tested |
| Roche cobas c 311, c 501, Hitachi 7600 | ASTM | `roche_cobas_c311.json` | `NA`, `K`, `CL` | **partial**: other tests use application numbers (ACN) to map from the analyzer's screen |
| Roche cobas c 111 | ASTM | `roche_cobas_c111.json` | test codes sent as-is (e.g. `413`) | **partial**: add a `keyword_map` |
| Abbott Afinion 2 | ASTM | `abbott_afinion2.json` | `HBA1C` | tested (HbA1c only; CRP, lipids, ACR to capture) |
| Abbott ARCHITECT c / i | ASTM | `abbott_architect.json` | `BHCG` | tested (B-hCG only; other assays to map) |
| Siemens DCA Vantage | ASTM | `siemens_dca_vantage.json` | `MALB`, `UCREA`, `ACR` | tested |
| Cepheid GeneXpert (MTB/RIF) | ASTM | `cepheid_genexpert.json` | `MTB`, `RIF` | tested |

Not supported yet (own formats, need a converter): bioMérieux mini VIDAS, Arkray SPOTCHEM EL.

## Notes per analyzer

- **Sysmex**: the sample ID is the barcode read by the analyzer. Set the host output to
  ASTM, "send automatically after analysis". QC runs are not imported.
- **Beckman DxH**: only patient runs (header processing ID `P`) are imported.
- **Horiba Pentra**: results with an alarm (status `W`) are imported, unreported ones (`X`)
  are not. Check the flags on the analyzer before verifying.
- **Roche cobas / Hitachi**: each test is identified by its *application number*. To map a
  new test, read the number on the analyzer (Utility > Application) and add it to
  `keyword_map` ([05-interpreters.md](05-interpreters.md), step 3). Never guess.
- **Abbott Afinion 2**: the sample ID is the scanned patient ID field.
- **Abbott ARCHITECT**: only the final result (type `F`) is imported, not the
  interpretation or the raw RLU.
- **PixCell HemoScreen** (HL7, port 2575): only patient runs (`OBS`) are imported, not QC
  (`LQC`) or proficiency tests (`PRF`).
- **Results with "<" or ">"** (below or above the detection limit) keep their sign in Bika.

## Standard analyses

The keywords all labs use (file `reference/analyses.json`, also in
`reference/elis-setup-data.xlsx`). Titles and units may be adapted by a lab; keywords may not.

| Keyword | Title | Unit | Category | Sample type |
| --- | --- | --- | --- | --- |
| `ALB` | Albumin | g/L | Chemistry | Serum |
| `WBC` | White blood cells (WBC) | 10*3/uL | Hematology | Whole blood EDTA |
| `RBC` | Red blood cells (RBC) | 10*6/uL | Hematology | Whole blood EDTA |
| `HGB` | Hemoglobin (HGB) | g/dL | Hematology | Whole blood EDTA |
| `PLT` | Platelets (PLT) | 10*3/uL | Hematology | Whole blood EDTA |
| `MTB` | Mycobacterium tuberculosis (GeneXpert) |  | Tuberculosis | Sputum |
| `RIF` | Rifampicin resistance (GeneXpert) |  | Tuberculosis | Sputum |
| `MALB` | Urine microalbumin | mg/L | Chemistry | Urine |
| `UCREA` | Urine creatinine | mg/dL | Chemistry | Urine |
| `ACR` | Urine albumin/creatinine ratio | mg/g | Chemistry | Urine |
| `HCT` | Hematocrit (HCT) | % | Hematology | Whole blood EDTA |
| `MCV` | Mean corpuscular volume (MCV) | fL | Hematology | Whole blood EDTA |
| `MCH` | Mean corpuscular hemoglobin (MCH) | pg | Hematology | Whole blood EDTA |
| `MCHC` | Mean corpuscular hemoglobin concentration (MCHC) | g/dL | Hematology | Whole blood EDTA |
| `RDW_CV` | Red cell distribution width (RDW-CV) | % | Hematology | Whole blood EDTA |
| `RDW_SD` | Red cell distribution width (RDW-SD) | fL | Hematology | Whole blood EDTA |
| `MPV` | Mean platelet volume (MPV) | fL | Hematology | Whole blood EDTA |
| `PDW` | Platelet distribution width (PDW) | fL | Hematology | Whole blood EDTA |
| `PLCR` | Platelet large cell ratio (P-LCR) | % | Hematology | Whole blood EDTA |
| `PCT` | Plateletcrit (PCT) | % | Hematology | Whole blood EDTA |
| `NEUT_PCT` | Neutrophils (%) | % | Hematology | Whole blood EDTA |
| `NEUT_ABS` | Neutrophils (#) | 10*3/uL | Hematology | Whole blood EDTA |
| `LYMPH_PCT` | Lymphocytes (%) | % | Hematology | Whole blood EDTA |
| `LYMPH_ABS` | Lymphocytes (#) | 10*3/uL | Hematology | Whole blood EDTA |
| `MONO_PCT` | Monocytes (%) | % | Hematology | Whole blood EDTA |
| `MONO_ABS` | Monocytes (#) | 10*3/uL | Hematology | Whole blood EDTA |
| `EO_PCT` | Eosinophils (%) | % | Hematology | Whole blood EDTA |
| `EO_ABS` | Eosinophils (#) | 10*3/uL | Hematology | Whole blood EDTA |
| `BASO_PCT` | Basophils (%) | % | Hematology | Whole blood EDTA |
| `BASO_ABS` | Basophils (#) | 10*3/uL | Hematology | Whole blood EDTA |
| `MXD_PCT` | Mid cells MXD (%) | % | Hematology | Whole blood EDTA |
| `MXD_ABS` | Mid cells MXD (#) | 10*3/uL | Hematology | Whole blood EDTA |
| `IG_PCT` | Immature granulocytes (%) | % | Hematology | Whole blood EDTA |
| `IG_ABS` | Immature granulocytes (#) | 10*3/uL | Hematology | Whole blood EDTA |
| `NRBC_PCT` | Nucleated red blood cells (/100 WBC) | /100 WBC | Hematology | Whole blood EDTA |
| `NRBC_ABS` | Nucleated red blood cells (#) | 10*3/uL | Hematology | Whole blood EDTA |
| `NA` | Sodium | mmol/L | Chemistry | Serum |
| `K` | Potassium | mmol/L | Chemistry | Serum |
| `CL` | Chloride | mmol/L | Chemistry | Serum |
| `HBA1C` | Glycated hemoglobin (HbA1c) | % | Chemistry | Whole blood EDTA |
| `BHCG` | Beta-hCG | mIU/mL | Chemistry | Serum |
