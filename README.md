# Offline PDF Quality Control (Python + Unsupervised Learning)

This project is a local/offline **quality-control application for book PDFs**. It checks:

- Empty pages
- Possible widow/orphan lines (heuristic)
- Page-number sequence jumps
- TOC entry/page mismatches
- Structurally anomalous pages using an **unsupervised robust outlier detector** (MAD-based distance)

## Why this fits your requirement

- **Python-based**
- Uses **unsupervised learning logic** for anomaly detection
- Runs **fully offline** on your local machine (no internet needed during runtime)

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install pypdf
pip install -e .
```

> If your environment has no internet, pre-download wheels once and install from local files.

## Usage

```bash
qc-pdf /path/to/book.pdf -o report.json
```

## Output

The tool writes a JSON report with:

- Overall `quality_status`
- All detected `issues`
- Per-page extracted `features`
- Detected TOC entries
