"""Konfigurasi aplikasi Sistem Pendukung Keputusan Weighted Product."""

from __future__ import annotations

import os
from datetime import timedelta
from typing import Any


ALTERNATIVES: list[dict[str, Any]] = [
    {"code": "A1", "name": "Zoom"},
    {"code": "A2", "name": "Google Meet"},
    {"code": "A3", "name": "Google Classroom", "aliases": ["Goggle Classroom"]},
    {"code": "A4", "name": "Microsoft Teams"},
    {"code": "A5", "name": "Edmodo"},
    {"code": "A6", "name": "LMS"},
    {"code": "A7", "name": "YouTube"},
    {"code": "A8", "name": "Discord"},
    {"code": "A9", "name": "WhatsApp"},
    {"code": "A10", "name": "Ruang Guru"},
    {"code": "A11", "name": "Zenius"},
    {"code": "A12", "name": "Quipper School"},
    {"code": "A13", "name": "Quizizz"},
    {"code": "A14", "name": "Kahoot!"},
    {"code": "A15", "name": "Google Forms"},
    {"code": "A16", "name": "School Box"},
    {"code": "A17", "name": "Open edX"},
    {"code": "A18", "name": "Whereby"},
    {"code": "A19", "name": "Nearpod"},
    {"code": "A20", "name": "Kelas Pintar"},
    {"code": "A21", "name": "Mentimeter"},
    {"code": "A22", "name": "Jitsi Meet"},
    {"code": "A23", "name": "Moodle"},
    {"code": "A24", "name": "Coursera"},
    {"code": "A25", "name": "Skype"},
]


CRITERIA: list[dict[str, Any]] = [
    {
        "code": "C1",
        "name": "Kemudahan Penggunaan",
        "attribute": "benefit",
        "reason": "Semakin mudah digunakan, semakin baik alternatif.",
        "question_phrase": "mudah digunakan",
    },
    {
        "code": "C2",
        "name": "Interaktivitas",
        "attribute": "benefit",
        "reason": "Semakin tinggi interaktivitas, semakin baik proses pembelajaran.",
        "question_phrase": "memiliki interaktivitas yang baik",
    },
    {
        "code": "C3",
        "name": "Efisiensi Penggunaan Data Internet",
        "attribute": "benefit",
        "reason": (
            "Kuesioner menilai tingkat kehematan kuota. Semakin hemat penggunaan data internet, "
            "semakin baik alternatif."
        ),
        "question_phrase": "hemat penggunaan kuota internet",
    },
    {
        "code": "C4",
        "name": "Fleksibilitas Waktu",
        "attribute": "benefit",
        "reason": "Semakin fleksibel waktu penggunaan, semakin baik alternatif.",
        "question_phrase": "fleksibel digunakan kapan saja",
    },
    {
        "code": "C5",
        "name": "Kapasitas Pengguna",
        "attribute": "benefit",
        "reason": "Semakin besar kapasitas pengguna, semakin baik alternatif.",
        "question_phrase": "mampu menampung banyak peserta",
    },
]


def _build_column_aliases() -> dict[str, list[str]]:
    """Membuat alias untuk kolom standar dan judul pertanyaan Google Forms."""

    aliases: dict[str, list[str]] = {}
    for alternative in ALTERNATIVES:
        alternative_code = alternative["code"]
        names = [alternative["name"], *alternative.get("aliases", [])]
        for criterion in CRITERIA:
            criterion_code = criterion["code"]
            standard = f"{alternative_code}_{criterion_code}"
            values = {
                standard,
                f"{alternative_code} - {alternative['name']} - {criterion['name']}",
                f"{alternative['name']} - {criterion['name']}",
                f"{alternative['name']}: {criterion['name']}",
                f"Nilai {criterion['name']} {alternative['name']}",
            }
            for outer_name in names:
                for inner_name in names:
                    values.add(
                        f"{alternative_code} - {outer_name} [{inner_name} {criterion['question_phrase']}]"
                    )
            aliases[standard] = sorted(values)
    return aliases


class Config:
    """Konfigurasi utama aplikasi Flask."""

    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    DATA_DIR = os.path.join(BASE_DIR, "data")
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
    USERS_DATA_FILE = os.path.join(DATA_DIR, "users.json")

    SECRET_KEY = os.getenv("SECRET_KEY", "change-this-spk-weighted-product-secret")
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024
    ALLOWED_EXTENSIONS = {"csv", "xlsx", "xls"}

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)

    LOGIN_MAX_ATTEMPTS = 5
    LOGIN_LOCK_MINUTES = 5
    RESET_LINK_MINUTES = 15

    PREVIEW_ROW_LIMIT = 5000
    REQUEST_TIMEOUT = 25
    UPLOAD_MAX_AGE_HOURS = 24

    LIKERT_MAPPING = {
        "sangat tidak setuju": 1,
        "tidak setuju": 2,
        "netral": 3,
        "setuju": 4,
        "sangat setuju": 5,
        "sts": 1,
        "ts": 2,
        "n": 3,
        "s": 4,
        "ss": 5,
    }

    ALTERNATIVES = ALTERNATIVES
    CRITERIA = CRITERIA
    COLUMN_ALIASES = _build_column_aliases()

    # Kata kunci ini digunakan sebagai pemetaan cadangan ketika judul Google Forms berubah sedikit.
    CRITERION_KEYWORDS = {
        "C1": ("mudah digunakan", "kemudahan penggunaan"),
        "C2": ("interaktivitas",),
        "C3": ("hemat penggunaan kuota internet", "efisiensi penggunaan data internet"),
        "C4": ("fleksibel digunakan kapan saja", "fleksibilitas waktu"),
        "C5": ("mampu menampung banyak peserta", "kapasitas pengguna"),
    }

    # Identitas resmi yang digunakan pada kop dan blok tanda tangan laporan PDF.
    REPORT_IDENTITY = {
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
    REPORT_TIMEZONE = "Asia/Jakarta"
