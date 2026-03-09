from __future__ import annotations

import argparse
from pathlib import Path

from .analyzer import analyze_pdf, save_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="qc-pdf",
        description="Offline QC checks for book PDFs (empty pages, TOC, page numbers, widows/orphans, anomalies).",
    )
    parser.add_argument("pdf", type=Path, help="Path to PDF file")
    parser.add_argument("-o", "--output", type=Path, default=Path("qc_report.json"), help="Output report JSON path")
    parser.add_argument(
        "--sensitivity",
        type=float,
        default=0.08,
        help="Anomaly sensitivity knob (reserved for future tuning)",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if not args.pdf.exists():
        parser.error(f"PDF not found: {args.pdf}")

    report = analyze_pdf(args.pdf, contamination=args.sensitivity)
    save_report(report, args.output)

    print(f"QC analysis complete: {args.output}")
    print(f"Status: {report['quality_status']} | Issues: {len(report['issues'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
