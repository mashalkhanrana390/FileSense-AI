"""Branded Report Generator — Excel (XLSX), CSV, and PDF for FileSense AI."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from backend.config import (
    APP_DEVELOPER,
    APP_NAME,
    APP_TAGLINE,
    APP_VERSION,
    REPORTS_DIR,
    format_bytes,
)
from backend.database import (
    get_latest_duplicate_scan,
    get_latest_scan,
    get_organization_history,
    log_activity,
)


def _build_dataset(report_type: str) -> tuple[str, list[dict[str, Any]], dict[str, str]]:
    """Return (title, rows, summary_kv) for a given report type."""
    if report_type == "scan_summary":
        latest = get_latest_scan()
        if not latest:
            return "Scan Summary Report", [], {"Note": "No scans recorded yet. Run a folder scan first."}
        rows = [
            {
                "Category": cat,
                "File Count": data.get("count", 0),
                "Size (Bytes)": data.get("size", 0),
                "Size": format_bytes(data.get("size", 0)),
                "Share (%)": data.get("percentage", 0),
            }
            for cat, data in latest.get("categories", {}).items()
        ]
        summary = {
            "Folder Scanned": latest["folder_path"],
            "Total Files": str(latest["total_files"]),
            "Total Folders": str(latest["total_folders"]),
            "Total Storage": format_bytes(latest["total_size"]),
            "Large Files Found": str(latest["large_files_count"]),
            "Scanned At": latest["created_at"],
        }
        return "Scan Summary Report", rows, summary

    if report_type == "duplicates":
        dup = get_latest_duplicate_scan()
        if not dup:
            return "Duplicate Files Report", [], {"Note": "No duplicate scan recorded yet."}
        rows = []
        for idx, grp in enumerate(dup.get("groups", []), start=1):
            for f_idx, f in enumerate(grp.get("files", []), start=1):
                rows.append({
                    "Group": idx,
                    "Role": "Original" if f_idx == 1 else "Duplicate",
                    "File Name": f.get("name", ""),
                    "Size": f.get("size_formatted", format_bytes(f.get("size", 0))),
                    "Category": f.get("category", ""),
                    "Modified": f.get("modified", ""),
                    "SHA-256": grp.get("hash", "")[:16] + "...",
                    "Full Path": f.get("path", ""),
                })
        summary = {
            "Folder Scanned": dup["folder_path"],
            "Duplicate Groups": str(dup["duplicate_groups"]),
            "Duplicate Files": str(dup["duplicate_files"]),
            "Potential Savings": format_bytes(dup["wasted_bytes"]),
            "Scanned At": dup["created_at"],
        }
        return "Duplicate Files Report", rows, summary

    if report_type == "storage":
        latest = get_latest_scan()
        if not latest:
            return "Storage Analysis Report", [], {"Note": "No scan data recorded yet."}
        rows = [
            {
                "Extension": ext,
                "File Count": data.get("count", 0),
                "Size (Bytes)": data.get("size", 0),
                "Size": data.get("size_formatted", format_bytes(data.get("size", 0))),
            }
            for ext, data in latest.get("extensions", {}).items()
        ]
        summary = {
            "Folder Scanned": latest["folder_path"],
            "Total Storage": format_bytes(latest["total_size"]),
            "Total Files": str(latest["total_files"]),
            "Scanned At": latest["created_at"],
        }
        return "Storage Extension Report", rows, summary

    if report_type == "organization":
        history = get_organization_history(limit=200)
        rows = [
            {
                "ID": h["id"],
                "Folder": h["folder_path"],
                "Mode": h["mode"],
                "Files Moved": h["files_moved"],
                "Files Skipped": h["files_skipped"],
                "Status": "Undone" if h["undone"] else "Applied",
                "Date": h["created_at"],
            }
            for h in history
        ]
        summary = {
            "Total Organization Runs": str(len(history)),
            "Total Files Moved": str(sum(h["files_moved"] for h in history)),
        }
        return "Organization History Report", rows, summary

    if report_type == "large_files":
        latest = get_latest_scan()
        rows = []
        folder = latest["folder_path"] if latest else ""
        if folder and Path(folder).exists():
            from backend.core.storage_analyzer import find_large_files
            data = find_large_files(Path(folder), min_size_mb=10.0, limit=200)
            for item in data.get("files", []):
                rows.append({
                    "File Name": item["name"],
                    "Size": item["size_formatted"],
                    "Size (Bytes)": item["size"],
                    "Category": item["category"],
                    "Extension": item["extension"],
                    "Modified": item["modified"],
                    "Full Path": item["path"],
                })
        summary = {
            "Folder": folder or "N/A",
            "Large Files (>=10 MB)": str(len(rows)),
        }
        return "Large Files Report", rows, summary

    raise ValueError(f"Unknown report type: {report_type}")


def generate_report(report_type: str, fmt: str = "xlsx") -> dict[str, Any]:
    """Generate a branded XLSX, CSV, or PDF report and return file metadata."""
    fmt = fmt.lower().strip()
    if fmt not in ("xlsx", "csv", "pdf"):
        raise ValueError("Unsupported format. Choose 'xlsx', 'csv', or 'pdf'.")

    title, rows, summary = _build_dataset(report_type)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"FileSenseAI_{report_type}_{ts}.{fmt}"
    out_path = REPORTS_DIR / filename

    if fmt == "csv":
        df = pd.DataFrame(rows) if rows else pd.DataFrame([summary])
        df.to_csv(out_path, index=False, encoding="utf-8-sig")

    elif fmt == "xlsx":
        _write_xlsx(out_path, title, rows, summary)

    elif fmt == "pdf":
        _write_pdf(out_path, title, rows, summary)

    log_activity(
        "report",
        f"Exported {title} ({fmt.upper()})",
        f"Saved to {filename}",
        str(out_path),
    )
    return {
        "filename": filename,
        "path": str(out_path),
        "format": fmt,
        "report_type": report_type,
        "title": title,
        "row_count": len(rows),
        "size": out_path.stat().st_size,
        "size_formatted": format_bytes(out_path.stat().st_size),
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def _write_xlsx(out_path: Path, title: str, rows: list[dict[str, Any]], summary: dict[str, str]) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "FileSense Report"

    header_fill = PatternFill(start_color="0B132B", end_color="0B132B", fill_type="solid")
    accent_fill = PatternFill(start_color="0E7490", end_color="0E7490", fill_type="solid")
    alt_fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")

    ws["A1"] = f"{APP_NAME} — {title}"
    ws["A1"].font = Font(name="Segoe UI", size=16, bold=True, color="FFFFFF")
    ws["A1"].fill = header_fill
    ws["A1"].alignment = Alignment(vertical="center", indent=1)
    ws.row_dimensions[1].height = 34

    ws["A2"] = f"{APP_TAGLINE} | v{APP_VERSION} | Developer: {APP_DEVELOPER} | Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    ws["A2"].font = Font(name="Segoe UI", size=9, italic=True, color="CBD5E1")
    ws["A2"].fill = header_fill
    ws["A2"].alignment = Alignment(vertical="center", indent=1)
    ws.row_dimensions[2].height = 20

    col_count = max(len(rows[0]) if rows else 2, 2)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=col_count)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=col_count)

    cur_row = 4
    ws.cell(row=cur_row, column=1, value="Summary").font = Font(name="Segoe UI", size=11, bold=True, color="0E7490")
    cur_row += 1
    for k, v in summary.items():
        c1 = ws.cell(row=cur_row, column=1, value=k)
        c2 = ws.cell(row=cur_row, column=2, value=v)
        c1.font = Font(name="Segoe UI", size=10, bold=True)
        c2.font = Font(name="Segoe UI", size=10)
        cur_row += 1

    cur_row += 1
    if rows:
        headers = list(rows[0].keys())
        for c_idx, h in enumerate(headers, start=1):
            cell = ws.cell(row=cur_row, column=c_idx, value=h)
            cell.font = Font(name="Segoe UI", size=10, bold=True, color="FFFFFF")
            cell.fill = accent_fill
            cell.alignment = Alignment(vertical="center", horizontal="left")
        ws.row_dimensions[cur_row].height = 24
        cur_row += 1

        for r_idx, row in enumerate(rows):
            for c_idx, h in enumerate(headers, start=1):
                cell = ws.cell(row=cur_row, column=c_idx, value=row.get(h, ""))
                cell.font = Font(name="Segoe UI", size=9.5)
                if r_idx % 2 == 1:
                    cell.fill = alt_fill
            cur_row += 1

        from openpyxl.utils import get_column_letter
        for col_idx, col_cells in enumerate(ws.columns, start=1):
            max_len = 12
            col_letter = get_column_letter(col_idx)
            for cell in col_cells[3:]:
                val = str(cell.value or "")
                max_len = max(max_len, min(60, len(val) + 3))
            ws.column_dimensions[col_letter].width = max_len
    else:
        ws.column_dimensions["A"].width = 28
        ws.column_dimensions["B"].width = 50

    wb.save(out_path)


def _write_pdf(out_path: Path, title: str, rows: list[dict[str, Any]], summary: dict[str, str]) -> None:
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import landscape, letter
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import inch
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    except ImportError as exc:
        raise RuntimeError(
            "PDF export requires the 'reportlab' package. Run: pip install reportlab"
        ) from exc

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=landscape(letter),
        leftMargin=0.45 * inch,
        rightMargin=0.45 * inch,
        topMargin=0.45 * inch,
        bottomMargin=0.45 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "FSTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "FSSub",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#475569"),
        spaceAfter=12,
    )

    elements = [
        Paragraph(f"{APP_NAME} — {title}", title_style),
        Paragraph(
            f"{APP_TAGLINE} | Version {APP_VERSION} | Developer: {APP_DEVELOPER} | "
            f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            sub_style,
        ),
    ]

    sum_data = [[k, v] for k, v in summary.items()]
    if sum_data:
        sum_table = Table(sum_data, colWidths=[2.2 * inch, 7.2 * inch])
        sum_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#e2e8f0")),
            ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#0f172a")),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        elements.append(sum_table)
        elements.append(Spacer(1, 14))

    if rows:
        headers = list(rows[0].keys())
        data = [headers]
        for row in rows[:250]:
            data.append([str(row.get(h, ""))[:65] for h in headers])

        avail_w = 10.1 * inch
        col_w = avail_w / len(headers)
        table = Table(data, colWidths=[col_w] * len(headers), repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0e7490")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 8),
            ("FONTSIZE", (0, 1), (-1, -1), 7.2),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e1")),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        elements.append(table)
    else:
        elements.append(Paragraph("No data rows available for this report yet.", styles["Normal"]))

    doc.build(elements)
