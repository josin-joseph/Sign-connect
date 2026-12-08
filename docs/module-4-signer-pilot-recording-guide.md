# Module 4 Signer Pilot Recording Guide

## Purpose

Collect a small, consented set of Module 3 landmark packets from signers who are not in the downloaded Kaggle datasets. This pilot will show whether the static classifier generalizes to new people. It is an evaluation dataset, not a replacement for the larger image set.

## Before recording

- Confirm the chosen signs and labels with an ISL teacher or fluent signer. This pilot's initial vocabulary is the static characters `1`–`9` and `A`–`Z`; do not assume that every downloaded class is a standard or unambiguous ISL sign.
- Check the terms for the downloaded datasets before reusing or redistributing them. Record the source and permission basis for newly collected samples.
- Explain the purpose, what will be stored, who can access it, and how a participant can withdraw. Get informed consent before recording. Use anonymous IDs such as `S001`; do not put participant names, phone numbers, or other direct identifiers in filenames or the manifest.
- Store consent records separately from the data, with access limited to the project owner. Delete withdrawn participants' files and manifest rows.
- Use at least five distinct signers for a useful pilot if possible. The existing split tool needs at least three signers and every label represented in every split; three signers is only a technical minimum, not a strong evaluation.

## Recording checklist

For each signer:

1. Assign an anonymous `signer_id` (for example `S001`). Assign a new `session_id` on another recording day or after a meaningful break (for example `S001_D1`, `S001_D2`).
2. Use the same Module 3 camera application and hand model that will be used by the recognizer. Record one static sign at a time and save one valid Module 3 JSON packet per repetition.
3. Ask the signer to hold the sign steadily for about one second. Capture a packet only when the intended hand or hands are visible and the packet's normalized landmarks are valid. Do not save camera frames or video unless separately approved and needed.
4. Collect every reviewed label in each session. Aim for at least five repetitions per label per signer per session, with a brief reset between repetitions. Keep the signer's hand configuration natural; do not coach them to imitate the downloaded images.
5. Record the actual label exactly as reviewed (`A`–`Z`, `1`–`9`) and the number of detected hands. If the sign is ambiguous, missed, or performed incorrectly, mark it for review and do not silently relabel it.
6. Vary ordinary capture conditions across sessions (lighting, background, distance, and camera position) while keeping hands clearly visible. Record notable conditions in a separate session notes file without personal identifiers.
7. Review the packets and manifest before training: all packet paths exist, sample IDs are unique, labels are approved, and signer IDs are consistent. Keep all sessions from one signer together when splitting.

## Suggested folder layout

Keep this layout under `services/ai/data/`; that directory is ignored by Git.

```text
data/
  raw/
    signer_pilot/
      packets/
        S001/
          S001_D1/
            S001_D1_A_001.json
            S001_D1_A_002.json
            S001_D1_1_001.json
        S002/
          S002_D1/
            ...
  manifests/
    signer_pilot_manifest.csv
```

Each JSON file should contain exactly one Module 3 packet. In the CSV, `source_file` is relative to the manifest directory, so a sample path from `data/manifests/signer_pilot_manifest.csv` looks like `../raw/signer_pilot/packets/S001/S001_D1/S001_D1_A_001.json`.

## Manifest format

Start from `services/ai/data/manifests/signer_pilot_template.csv`. Use one row per packet:

| Column | Meaning | Example |
| --- | --- | --- |
| `sample_id` | Unique sample/repetition ID | `S001_D1_A_001` |
| `signer_id` | Anonymous person ID; identical across that person's sessions | `S001` |
| `session_id` | Recording session; must map to exactly one signer | `S001_D1` |
| `label` | ISL-reviewed static character | `A` |
| `hand_count` | Detected hands in the packet (`1` or `2`) | `1` |
| `source_file` | One-packet JSON path, relative to the manifest | `../raw/signer_pilot/packets/S001/S001_D1/S001_D1_A_001.json` |

Do not add the `split` column to the input template. Generate it after data collection, inspect the signer allocation, and then train:

```powershell
Set-Location services/ai
python -m src.split_manifest data/manifests/signer_pilot_manifest.csv --output data/manifests/signer_pilot_split.csv
python -m src.train_static data/manifests/signer_pilot_split.csv --output models/static/signer_pilot.joblib
```

The splitter assigns whole signers to train, validation, or test and errors if a label is absent from any split. If it errors, collect more signers or narrow the pilot vocabulary with the ISL reviewer; do not move individual samples between splits to force a result. With a small pilot, the generated split can vary in signer counts, so inspect it before training and report the number of signers and samples per split alongside the metrics.

## Current workflow boundary

The existing manifest trainer accepts Module 3 JSON packets. It does not yet provide a labeled recording interface or automatically save one packet per repetition. For now, preserve one packet per file and keep the manifest metadata with it. If collecting ordinary photos or video instead, do not put image/video paths into this packet manifest; an image/video importer with signer-aware splitting must be added first.

## Report with the results

Record the reviewed vocabulary, consent/permission process (without personal details), number of signers, sessions, and samples per label, split signer IDs, per-class metrics, and common errors. Keep the final test signers unseen until the model and confidence threshold have been selected using training and validation data.
