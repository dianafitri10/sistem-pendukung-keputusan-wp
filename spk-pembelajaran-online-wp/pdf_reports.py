"""Pembuatan empat laporan PDF untuk Sistem Pendukung Keputusan."""

from __future__ import annotations

import os
from datetime import datetime
from zoneinfo import ZoneInfo
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from io import BytesIO
from typing import Any, Iterable, Sequence

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    LongTable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from wp_engine import WeightedProductResult

PRIMARY = colors.HexColor("#0066AE")
PRIMARY_DARK = colors.HexColor("#083B8E")
HEADER_BLUE = colors.HexColor("#9CD6FF")
SECONDARY_BLUE = colors.HexColor("#C2E6FF")
ROW_BLUE = colors.HexColor("#DBF0FF")
LIGHT_BLUE = colors.HexColor("#EEF5FF")
TEXT = colors.HexColor("#142033")
MUTED = colors.HexColor("#64748B")
BORDER = colors.HexColor("#DCE6F4")


DAYS_ID = (
    "Senin",
    "Selasa",
    "Rabu",
    "Kamis",
    "Jumat",
    "Sabtu",
    "Minggu",
)
MONTHS_ID = (
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
)

DEFAULT_REPORT_IDENTITY: dict[str, str] = {
    "university": "UNIVERSITAS INDRAPRASTA PGRI",
    "faculty": "FAKULTAS TEKNIK DAN ILMU KOMPUTER",
    "program": "PROGRAM STUDI TEKNIK INFORMATIKA",
    "address": "Jl. Raya Tengah No. 80, Kelurahan Gedong, Pasar Rebo, Jakarta Timur 13760",
    "phone": "Telepon: (021) 87781300 / 87797409",
    "city": "Jakarta",
    "signer_role": "Penanggung Jawab / Peneliti",
    "signer_name": "Diana Fitri Ananda",
    "signer_id_label": "NPM",
    "signer_id": "202243501494",
}


def _report_now(timezone_name: str = "Asia/Jakarta") -> datetime:
    """Mengembalikan waktu lokal laporan dengan zona waktu yang eksplisit."""

    try:
        timezone = ZoneInfo(timezone_name)
    except Exception:
        timezone = ZoneInfo("Asia/Jakarta")
    return datetime.now(timezone)


def format_hari_tanggal_id(value: datetime) -> str:
    """Memformat tanggal menjadi bahasa Indonesia, misalnya Senin, 24 Juli 2023."""

    return f"{DAYS_ID[value.weekday()]}, {value.day} {MONTHS_ID[value.month - 1]} {value.year}"


def _resolve_identity(identity: dict[str, str] | None) -> dict[str, str]:
    resolved = dict(DEFAULT_REPORT_IDENTITY)
    if identity:
        resolved.update({key: str(value) for key, value in identity.items() if value is not None})
    return resolved


def format_number_id(value: Any, decimals: int = 6) -> str:
    if value is None:
        return "-"
    try:
        numeric = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return str(value)
    quantizer = Decimal("1") if decimals == 0 else Decimal("1." + "0" * decimals)
    rounded = numeric.quantize(quantizer, rounding=ROUND_HALF_UP)
    text = f"{rounded:,.{decimals}f}"
    text = text.replace(",", "X").replace(".", ",").replace("X", ".")
    if decimals:
        text = text.rstrip("0").rstrip(",")
    return text


class NumberedCanvasMixin:
    """Mixin sederhana untuk footer dan nomor halaman."""


def _draw_header_footer(canvas: Any, document: Any) -> None:
    canvas.saveState()
    width, height = document.pagesize
    canvas.setStrokeColor(BORDER)
    canvas.setLineWidth(0.5)
    canvas.line(document.leftMargin, 1.25 * cm, width - document.rightMargin, 1.25 * cm)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(document.leftMargin, 0.78 * cm, "Sistem Pendukung Keputusan Metode Pembelajaran Online")
    canvas.drawRightString(width - document.rightMargin, 0.78 * cm, f"Halaman {canvas.getPageNumber()}")
    canvas.restoreState()


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "ReportTitle",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=17,
            leading=21,
            textColor=PRIMARY_DARK,
            alignment=TA_CENTER,
            spaceAfter=8,
        ),
        "subtitle": ParagraphStyle(
            "ReportSubtitle",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=13,
            textColor=MUTED,
            alignment=TA_CENTER,
            spaceAfter=12,
        ),
        "letterhead_university": ParagraphStyle(
            "LetterheadUniversity",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=13.5,
            leading=15.5,
            textColor=colors.black,
            alignment=TA_CENTER,
            spaceAfter=1,
        ),
        "letterhead_faculty": ParagraphStyle(
            "LetterheadFaculty",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10.5,
            leading=12.5,
            textColor=colors.black,
            alignment=TA_CENTER,
            spaceAfter=0,
        ),
        "letterhead_program": ParagraphStyle(
            "LetterheadProgram",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=11.5,
            textColor=colors.black,
            alignment=TA_CENTER,
            spaceAfter=1,
        ),
        "letterhead_address": ParagraphStyle(
            "LetterheadAddress",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.2,
            leading=9,
            textColor=colors.black,
            alignment=TA_CENTER,
        ),
        "signature": ParagraphStyle(
            "Signature",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=12,
            textColor=colors.black,
            alignment=TA_CENTER,
        ),
        "signature_bold": ParagraphStyle(
            "SignatureBold",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=12,
            textColor=colors.black,
            alignment=TA_CENTER,
        ),
        "heading": ParagraphStyle(
            "SectionHeading",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=15,
            textColor=PRIMARY_DARK,
            spaceBefore=8,
            spaceAfter=7,
        ),
        "body": ParagraphStyle(
            "Body",
            parent=base["BodyText"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=12,
            textColor=TEXT,
            alignment=TA_LEFT,
        ),
        "small": ParagraphStyle(
            "Small",
            parent=base["BodyText"],
            fontName="Helvetica",
            fontSize=7,
            leading=9,
            textColor=TEXT,
        ),
        "cell": ParagraphStyle(
            "Cell",
            parent=base["BodyText"],
            fontName="Helvetica",
            fontSize=6.5,
            leading=8,
            textColor=TEXT,
        ),
        "cell_header": ParagraphStyle(
            "CellHeader",
            parent=base["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=6.8,
            leading=8,
            textColor=colors.black,
            alignment=TA_CENTER,
        ),
    }


def _paragraph(value: Any, style: ParagraphStyle) -> Paragraph:
    text = "-" if value is None else str(value)
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return Paragraph(text, style)


def _document_header(
    story: list[Any],
    title: str,
    result: WeightedProductResult,
    logo_path: str | None,
    styles: dict[str, ParagraphStyle],
    *,
    available_width: float,
    identity: dict[str, str],
    printed_at: datetime,
) -> None:
    """Membuat kop surat resmi, identitas laporan, hari, dan tanggal cetak."""

    logo_cell: Any = ""
    if logo_path and os.path.exists(logo_path):
        logo_cell = Image(logo_path, width=2.2 * cm, height=2.16 * cm)
        logo_cell.hAlign = "CENTER"

    letterhead_text = [
        Paragraph(identity["university"], styles["letterhead_university"]),
        Paragraph(identity["faculty"], styles["letterhead_faculty"]),
        Paragraph(identity["program"], styles["letterhead_program"]),
        Paragraph(
            f"{identity['address']}<br/>{identity['phone']}",
            styles["letterhead_address"],
        ),
    ]
    logo_width = 2.5 * cm
    letterhead = Table(
        [[logo_cell, letterhead_text]],
        colWidths=[logo_width, max(available_width - logo_width, 1 * cm)],
        hAlign="CENTER",
    )
    letterhead.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (0, 0), "CENTER"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
            ]
        )
    )
    story.append(letterhead)
    story.append(Spacer(1, 0.06 * cm))
    story.append(HRFlowable(width="100%", thickness=1.35, color=colors.black, spaceBefore=0, spaceAfter=0))
    story.append(Spacer(1, 0.05 * cm))
    story.append(HRFlowable(width="100%", thickness=0.45, color=colors.black, spaceBefore=0, spaceAfter=0))
    story.append(Spacer(1, 0.26 * cm))

    story.append(Paragraph(title, styles["title"]))
    story.append(
        Paragraph(
            "Sistem Pendukung Keputusan Metode Pembelajaran Online Menggunakan Metode Weighted Product",
            styles["subtitle"],
        )
    )
    metadata = [
        ["Hari, Tanggal", format_hari_tanggal_id(printed_at)],
        ["Waktu Cetak", printed_at.strftime("%H.%M.%S WIB")],
        ["Sumber Data", result.source_name],
        ["Nama Peneliti", identity["signer_name"]],
        [identity["signer_id_label"], identity["signer_id"]],
    ]
    story.append(_simple_key_value_table(metadata, styles, total_width=available_width))
    story.append(Spacer(1, 0.25 * cm))


def _signature_story(
    story: list[Any],
    styles: dict[str, ParagraphStyle],
    *,
    available_width: float,
    identity: dict[str, str],
    printed_at: datetime,
) -> None:
    """Menambahkan blok tanda tangan formal pada akhir setiap laporan PDF."""

    signature_width = min(8.2 * cm, available_width * 0.44)
    signature_flowables = [
        Paragraph(
            f"{identity['city']}, {format_hari_tanggal_id(printed_at)}",
            styles["signature"],
        ),
        Spacer(1, 0.18 * cm),
        Paragraph(identity["signer_role"], styles["signature"]),
        Spacer(1, 2.0 * cm),
        Paragraph(f"<u>{identity['signer_name']}</u>", styles["signature_bold"]),
        Paragraph(
            f"{identity['signer_id_label']}. {identity['signer_id']}",
            styles["signature"],
        ),
    ]
    signature_table = Table(
        [["", signature_flowables]],
        colWidths=[max(available_width - signature_width, 1 * cm), signature_width],
        hAlign="LEFT",
    )
    signature_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    story.append(Spacer(1, 0.65 * cm))
    story.append(KeepTogether([signature_table]))

def _simple_key_value_table(
    rows: Sequence[Sequence[Any]],
    styles: dict[str, ParagraphStyle],
    *,
    total_width: float | None = None,
) -> Table:
    data = [[_paragraph(key, styles["small"]), _paragraph(value, styles["small"])] for key, value in rows]
    if total_width is None:
        total_width = 16.4 * cm
    key_width = min(4.2 * cm, total_width * 0.30)
    table = Table(data, colWidths=[key_width, max(total_width - key_width, 1 * cm)])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), LIGHT_BLUE),
                ("TEXTCOLOR", (0, 0), (-1, -1), TEXT),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.45, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return table


def _data_table(
    headers: Sequence[str],
    rows: Iterable[Sequence[Any]],
    styles: dict[str, ParagraphStyle],
    col_widths: Sequence[float] | None = None,
    repeat_rows: int = 1,
) -> LongTable:
    data: list[list[Any]] = [[_paragraph(header, styles["cell_header"]) for header in headers]]
    for row in rows:
        data.append([_paragraph(value, styles["cell"]) for value in row])
    table = LongTable(data, colWidths=col_widths, repeatRows=repeat_rows, hAlign="LEFT")
    commands = [
        ("BACKGROUND", (0, 0), (-1, 0), HEADER_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.black),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    for index in range(1, len(data)):
        if index % 2 == 0:
            commands.append(("BACKGROUND", (0, index), (-1, index), SECONDARY_BLUE))
    table.setStyle(TableStyle(commands))
    return table


def _summary_story(
    story: list[Any], result: WeightedProductResult, styles: dict[str, ParagraphStyle]
) -> None:
    analysis = result.analysis
    story.append(Paragraph("Ringkasan Hasil Keputusan", styles["heading"]))
    summary_rows = [
        ["Jumlah Data Awal", format_number_id(analysis["initial_rows"], 0)],
        ["Jumlah Responden Valid", format_number_id(analysis["valid_rows"], 0)],
        ["Jumlah Alternatif", format_number_id(analysis["alternative_count"], 0)],
        ["Jumlah Kriteria", format_number_id(analysis["criterion_count"], 0)],
        ["Atribut Benefit", format_number_id(analysis["benefit_count"], 0)],
        ["Atribut Cost", format_number_id(analysis["cost_count"], 0)],
        ["Total Bobot Awal", format_number_id(analysis["total_initial_weight"], 6)],
        ["Total Bobot Normalisasi", format_number_id(analysis["total_normalized_weight"], 10)],
        ["Metode Terbaik", f"{analysis['best_alternative_code']} - {analysis['best_alternative_name']}"],
        ["Nilai V Tertinggi", format_number_id(analysis["best_v_value"], 10)],
    ]
    story.append(_simple_key_value_table(summary_rows, styles))

    story.append(Paragraph("Bobot dan Jenis Atribut", styles["heading"]))
    rows = [
        [
            item["criterion_code"],
            item["criterion_name"],
            format_number_id(item["normalized_weight"], 10),
            item["attribute"],
            format_number_id(item["adjusted_weight"], 10),
        ]
        for item in result.adjusted_weight_records
    ]
    story.append(
        _data_table(
            ["Kode", "Kriteria", "Bobot Normalisasi", "Atribut", "Bobot Disesuaikan"],
            rows,
            styles,
            [1.5 * cm, 5.2 * cm, 3.3 * cm, 2.2 * cm, 3.3 * cm],
        )
    )
    story.append(Spacer(1, 0.18 * cm))
    story.append(
        Paragraph(
            f"Rekomendasi sistem adalah <b>{analysis['best_alternative_name']}</b> karena memperoleh nilai "
            f"preferensi V tertinggi sebesar <b>{format_number_id(analysis['best_v_value'], 10)}</b>.",
            styles["body"],
        )
    )


def _preprocessing_story(
    story: list[Any], result: WeightedProductResult, styles: dict[str, ParagraphStyle]
) -> None:
    summary = result.cleaning_summary
    story.append(Paragraph("Ringkasan Preprocessing Data", styles["heading"]))
    summary_rows = [
        ["Jumlah Baris Awal", format_number_id(summary["initial_rows"], 0)],
        ["Baris Kosong", format_number_id(summary["empty_rows"], 0)],
        ["Baris Duplikat", format_number_id(summary["duplicate_rows"], 0)],
        ["Baris dengan Nilai Hilang", format_number_id(summary["missing_value_rows"], 0)],
        ["Baris dengan Nilai Tidak Valid", format_number_id(summary["invalid_value_rows"], 0)],
        ["Nilai Non-finite", format_number_id(summary["non_finite_rows"], 0)],
        ["Jumlah Responden Valid", format_number_id(summary["valid_rows"], 0)],
        ["Jumlah Responden Dihapus", format_number_id(summary["removed_rows"], 0)],
        ["Jumlah Kolom Awal", format_number_id(summary["initial_columns"], 0)],
        ["Jumlah Kolom Penilaian", format_number_id(summary["assessment_columns"], 0)],
        ["Persentase Data Valid", format_number_id(summary["valid_percentage"], 2) + "%"],
        ["Waktu Pemrosesan", format_number_id(summary["processing_seconds"], 4) + " detik"],
    ]
    story.append(_simple_key_value_table(summary_rows, styles))
    story.append(Paragraph("Data Bersih", styles["heading"]))

    records = result.clean_records[:100]
    if not records:
        story.append(Paragraph("Tidak ada data bersih yang dapat ditampilkan.", styles["body"]))
        return
    assessment_headers = {
        f"{alternative['code']}_{criterion['code']}"
        for alternative in result.alternatives
        for criterion in result.criteria
    }
    identity_headers = [
        header for header in records[0].keys() if header not in assessment_headers
    ][:5]
    headers = [*identity_headers, "Rata-rata Penilaian", "Jumlah Nilai Valid"]
    rows = []
    for record in records:
        numeric_values = [
            float(record[header])
            for header in assessment_headers
            if record.get(header) is not None
        ]
        average_value = sum(numeric_values) / len(numeric_values) if numeric_values else 0.0
        rows.append(
            [
                *[record.get(header, "-") for header in identity_headers],
                format_number_id(average_value, 4),
                format_number_id(len(numeric_values), 0),
            ]
        )
    available_width = landscape(A4)[0] - 2.2 * cm
    col_width = available_width / max(len(headers), 1)
    story.append(_data_table(headers, rows, styles, [col_width] * len(headers)))
    story.append(Spacer(1, 0.12 * cm))
    story.append(
        Paragraph(
            "PDF menampilkan identitas utama dan ringkasan nilai setiap responden. Seluruh 125 kolom penilaian tersedia pada laporan CSV atau XLSX.",
            styles["small"],
        )
    )
    if len(result.clean_records) > 100:
        story.append(Spacer(1, 0.12 * cm))
        story.append(
            Paragraph(
                f"PDF menampilkan 100 dari {len(result.clean_records)} baris. Seluruh data tersedia pada laporan CSV atau XLSX.",
                styles["small"],
            )
        )


def _calculation_story(
    story: list[Any], result: WeightedProductResult, styles: dict[str, ParagraphStyle]
) -> None:
    story.append(Paragraph("1. Data Alternatif", styles["heading"]))
    story.append(
        _data_table(
            ["Kode", "Nama Alternatif"],
            [[item["code"], item["name"]] for item in result.alternatives],
            styles,
            [2.5 * cm, 13.5 * cm],
        )
    )

    story.append(Paragraph("2. Data Kriteria dan Atribut", styles["heading"]))
    story.append(
        _data_table(
            ["Kode", "Nama Kriteria", "Atribut", "Alasan"],
            [[item["code"], item["name"], item["attribute"].title(), item["reason"]] for item in result.criteria],
            styles,
            [1.6 * cm, 4.8 * cm, 2.3 * cm, 10.5 * cm],
        )
    )

    story.append(Paragraph("3. Bobot Awal dan Normalisasi", styles["heading"]))
    story.append(
        _data_table(
            ["Kode", "Bobot Awal", "Perhitungan", "Bobot Normalisasi"],
            [
                [
                    item["criterion_code"],
                    format_number_id(item["initial_weight"], 6),
                    item["calculation"],
                    format_number_id(item["normalized_weight"], 10),
                ]
                for item in result.normalized_weight_records
            ],
            styles,
            [1.5 * cm, 2.8 * cm, 10.5 * cm, 3.5 * cm],
        )
    )

    story.append(Paragraph("4. Penyesuaian Bobot Benefit dan Cost", styles["heading"]))
    story.append(
        _data_table(
            ["Kode", "Atribut", "Bobot Normalisasi", "Bobot Disesuaikan"],
            [
                [
                    item["criterion_code"],
                    item["attribute"],
                    format_number_id(item["normalized_weight"], 10),
                    format_number_id(item["adjusted_weight"], 10),
                ]
                for item in result.adjusted_weight_records
            ],
            styles,
            [1.8 * cm, 3 * cm, 5 * cm, 5 * cm],
        )
    )

    story.append(Paragraph("5. Matriks Keputusan", styles["heading"]))
    matrix_headers = ["Kode", "Nama Alternatif"] + [item["code"] for item in result.criteria]
    matrix_rows = [
        [
            item["alternative_code"],
            item["alternative_name"],
            *[format_number_id(item[criterion["code"]], 4) for criterion in result.criteria],
        ]
        for item in result.decision_matrix_records
    ]
    story.append(
        _data_table(
            matrix_headers,
            matrix_rows,
            styles,
            [1.5 * cm, 5 * cm] + [2.3 * cm] * len(result.criteria),
        )
    )

    story.append(PageBreak())
    story.append(Paragraph("6. Perhitungan Vektor S", styles["heading"]))
    story.append(
        _data_table(
            ["Kode", "Nama Alternatif", "Perhitungan Vektor S", "Nilai S"],
            [
                [
                    item["alternative_code"],
                    item["alternative_name"],
                    item["calculation"],
                    format_number_id(item["s_value"], 10),
                ]
                for item in result.s_records
            ],
            styles,
            [1.4 * cm, 4.4 * cm, 11.1 * cm, 3.2 * cm],
        )
    )

    story.append(Paragraph("7. Perhitungan Vektor V", styles["heading"]))
    story.append(
        _data_table(
            ["Kode", "Nama Alternatif", "Nilai S", "Total S", "Perhitungan V", "Nilai V"],
            [
                [
                    item["alternative_code"],
                    item["alternative_name"],
                    format_number_id(item["s_value"], 10),
                    format_number_id(item["total_s"], 10),
                    item["calculation"],
                    format_number_id(item["v_value"], 10),
                ]
                for item in result.v_records
            ],
            styles,
            [1.3 * cm, 3.8 * cm, 2.7 * cm, 2.7 * cm, 7.5 * cm, 2.7 * cm],
        )
    )

    story.append(Paragraph("8. Pemeringkatan Alternatif", styles["heading"]))
    story.append(
        _data_table(
            ["Peringkat", "Kode", "Nama Alternatif", "Nilai S", "Nilai V", "Rekomendasi"],
            [
                [
                    item["rank"],
                    item["alternative_code"],
                    item["alternative_name"],
                    format_number_id(item["s_value"], 10),
                    format_number_id(item["v_value"], 10),
                    item["recommendation"],
                ]
                for item in result.ranking_records
            ],
            styles,
            [1.8 * cm, 1.4 * cm, 4.5 * cm, 3 * cm, 3 * cm, 6 * cm],
        )
    )


def _matrix_chart(result: WeightedProductResult) -> BytesIO:
    figure, axis = plt.subplots(figsize=(11.5, 7.0))
    labels = result.analysis["criterion_codes"]
    for dataset in result.analysis["matrix_chart_datasets"]:
        axis.plot(
            labels,
            dataset["data"],
            marker="o",
            linewidth=1.25,
            markersize=3.5,
            label=f"{dataset['code']} - {dataset['label']}",
        )
    axis.set_title("Perbandingan Nilai Rata-Rata Alternatif pada Setiap Kriteria")
    axis.set_xlabel("Kriteria")
    axis.set_ylabel("Nilai Rata-Rata")
    axis.set_ylim(0, 5.3)
    axis.grid(True, alpha=0.25)
    axis.legend(
        fontsize=6.5,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.16),
        ncol=5,
        frameon=False,
    )
    figure.subplots_adjust(bottom=0.34)
    buffer = BytesIO()
    figure.savefig(buffer, format="png", dpi=160, bbox_inches="tight")
    plt.close(figure)
    buffer.seek(0)
    return buffer


def _ranking_chart(result: WeightedProductResult) -> BytesIO:
    figure, axis = plt.subplots(figsize=(12.5, 6.0))
    labels = result.analysis["ranking_chart_codes"]
    values = result.analysis["ranking_chart_values"]
    bars = axis.bar(labels, values)
    axis.set_title("Nilai Preferensi dan Pemeringkatan Alternatif")
    axis.set_xlabel("Alternatif")
    axis.set_ylabel("Nilai V")
    axis.grid(True, axis="y", alpha=0.25)
    axis.tick_params(axis="x", labelrotation=65, labelsize=7)
    for bar, value in zip(bars, values):
        axis.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height(),
            f"{value:.4f}",
            ha="center",
            va="bottom",
            fontsize=5.5,
            rotation=90,
        )
    figure.subplots_adjust(bottom=0.25, top=0.90)
    buffer = BytesIO()
    figure.savefig(buffer, format="png", dpi=160, bbox_inches="tight")
    plt.close(figure)
    buffer.seek(0)
    return buffer


def _visualization_story(
    story: list[Any], result: WeightedProductResult, styles: dict[str, ParagraphStyle]
) -> None:
    story.append(Paragraph("Visualisasi Matriks Keputusan", styles["heading"]))
    matrix_buffer = _matrix_chart(result)
    story.append(Image(matrix_buffer, width=20.5 * cm, height=9.2 * cm))
    story.append(PageBreak())
    story.append(Paragraph("Visualisasi Nilai Preferensi", styles["heading"]))
    ranking_buffer = _ranking_chart(result)
    story.append(Image(ranking_buffer, width=20.5 * cm, height=9.2 * cm))
    story.append(PageBreak())
    story.append(Paragraph("Tabel Pemeringkatan", styles["heading"]))
    story.append(
        _data_table(
            ["Peringkat", "Kode", "Nama Alternatif", "Nilai S", "Nilai V", "Keterangan"],
            [
                [
                    item["rank"],
                    item["alternative_code"],
                    item["alternative_name"],
                    format_number_id(item["s_value"], 10),
                    format_number_id(item["v_value"], 10),
                    item["recommendation"],
                ]
                for item in result.ranking_records
            ],
            styles,
            [2 * cm, 1.8 * cm, 6 * cm, 3.5 * cm, 3.5 * cm, 7 * cm],
        )
    )
    analysis = result.analysis
    story.append(Spacer(1, 0.25 * cm))
    story.append(
        Paragraph(
            f"Alternatif terbaik adalah <b>{analysis['best_alternative_code']} - {analysis['best_alternative_name']}</b> "
            f"dengan nilai preferensi V sebesar <b>{format_number_id(analysis['best_v_value'], 10)}</b>.",
            styles["body"],
        )
    )


def create_pdf_report(
    report_type: str,
    result: WeightedProductResult,
    *,
    logo_path: str | None = None,
    identity: dict[str, str] | None = None,
    timezone_name: str = "Asia/Jakarta",
) -> BytesIO:
    """Membuat salah satu dari empat laporan PDF dan mengembalikan buffer."""

    report_type = report_type.lower()
    titles = {
        "ringkasan": "Laporan Ringkasan Hasil Keputusan",
        "preprocessing": "Laporan Preprocessing Data",
        "perhitungan": "Laporan Perhitungan Weighted Product",
        "visualisasi": "Laporan Visualisasi dan Pemeringkatan",
    }
    if report_type not in titles:
        raise ValueError("Jenis laporan PDF tidak dikenali.")

    page_size = landscape(A4) if report_type in {"preprocessing", "perhitungan", "visualisasi"} else A4
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=page_size,
        rightMargin=1.1 * cm,
        leftMargin=1.1 * cm,
        topMargin=1.05 * cm,
        bottomMargin=1.55 * cm,
        title=titles[report_type],
        author="Diana Fitri Ananda",
    )
    styles = _styles()
    story: list[Any] = []
    resolved_identity = _resolve_identity(identity)
    printed_at = _report_now(timezone_name)
    _document_header(
        story,
        titles[report_type],
        result,
        logo_path,
        styles,
        available_width=document.width,
        identity=resolved_identity,
        printed_at=printed_at,
    )

    if report_type == "ringkasan":
        _summary_story(story, result, styles)
    elif report_type == "preprocessing":
        _preprocessing_story(story, result, styles)
    elif report_type == "perhitungan":
        _calculation_story(story, result, styles)
    else:
        _visualization_story(story, result, styles)

    _signature_story(
        story,
        styles,
        available_width=document.width,
        identity=resolved_identity,
        printed_at=printed_at,
    )

    document.build(story, onFirstPage=_draw_header_footer, onLaterPages=_draw_header_footer)
    buffer.seek(0)
    return buffer
