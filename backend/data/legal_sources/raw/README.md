# Legal Corpus — Raw Sources Directory

This directory holds authoritative legal text files obtained from official
Government of India sources.

## Directory Structure

```
raw/
├── constitution/
│   └── constitution_of_india.txt
├── ipc/
│   └── ipc_1860.txt
├── bns/
│   └── bns_2023.txt
├── crpc/
│   └── crpc_1973.txt
├── rti/
│   └── rti_act_2005.txt
└── consumer/
    └── consumer_protection_2019.txt
```

## How to Obtain Files

All files must be downloaded from **official Government of India portals only**.

See `registry.yaml` for exact download URLs and instructions for each source.

## Important Rules

1. **Never fabricate legal text.** Only place files from official sources here.
2. **Do not rename files** — the registry paths must match exactly.
3. After placing a file, change its `status` to `"ready"` in `registry.yaml`.
4. Run `python scripts/ingest_corpus.py` to ingest.

## File Format

Accepted formats:
- `.txt` — UTF-8 plain text (preferred for accuracy)
- `.pdf` — Will be auto-extracted during ingestion (may lose formatting)

For best chunking quality, plain UTF-8 text is strongly preferred.
