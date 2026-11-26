"""Mesin preprocessing dan perhitungan metode Weighted Product.

PETA LOKASI RUMUS WEIGHTED PRODUCT DI FILE INI
------------------------------------------------
1. Pembentukan matriks keputusan X = [x_ij]
   Fungsi: build_decision_matrix()

2. Normalisasi bobot
   Rumus: W_j = w_j / sum(w_j)
   Fungsi: normalize_weights()

3. Penyesuaian bobot berdasarkan atribut
   Benefit  -> bobot tetap positif
   Cost     -> bobot dibuat negatif
   Fungsi: adjust_weights()

4. Perhitungan vektor S
   Rumus: S_i = product(x_ij ** W_j)
   Fungsi: calculate_s_vectors()

5. Perhitungan vektor V
   Rumus: V_i = S_i / sum(S_i)
   Fungsi: calculate_v_vectors()

6. Pemeringkatan alternatif
   Dasar: nilai V terbesar menjadi peringkat pertama
   Fungsi: rank_alternatives()

7. Urutan lengkap proses Weighted Product
   Fungsi: run_weighted_product()
"""

from __future__ import annotations

import math
import os
import re
from dataclasses import asdict, dataclass
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any, Mapping, Sequence
from urllib.parse import parse_qs, quote, urlparse

import numpy as np
import pandas as pd
import requests


class WeightedProductError(Exception):
    """Kesalahan yang dapat ditampilkan kepada pengguna aplikasi."""


@dataclass
class WeightedProductResult:
    """Seluruh keluaran preprocessing dan perhitungan Weighted Product."""

    source_name: str
    raw_records: list[dict[str, Any]]
    transformed_records: list[dict[str, Any]]
    clean_records: list[dict[str, Any]]
    cleaning_summary: dict[str, Any]
    alternatives: list[dict[str, Any]]
    criteria: list[dict[str, Any]]
    decision_matrix_records: list[dict[str, Any]]
    weight_records: list[dict[str, Any]]
    normalized_weight_records: list[dict[str, Any]]
    adjusted_weight_records: list[dict[str, Any]]
    s_records: list[dict[str, Any]]
    v_records: list[dict[str, Any]]
    ranking_records: list[dict[str, Any]]
    analysis: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        """Mengubah hasil ke dictionary serializable."""

        return asdict(self)


def _normalize_header(value: Any) -> str:
    text = str(value).replace("\n", " ").replace("\r", " ").strip().lower()
    text = re.sub(r"\s+", " ", text)
    return text


def _clean_scalar(value: Any) -> Any:
    if pd.isna(value):
        return None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    return value


def _records(dataframe: pd.DataFrame, limit: int | None = None) -> list[dict[str, Any]]:
    frame = dataframe if limit is None else dataframe.head(limit)
    output: list[dict[str, Any]] = []
    for row in frame.to_dict(orient="records"):
        output.append({str(key): _clean_scalar(value) for key, value in row.items()})
    return output


def _extract_spreadsheet_id(url: str) -> str:
    match = re.search(r"/spreadsheets/d/([a-zA-Z0-9_-]+)", url)
    if not match:
        raise WeightedProductError("URL Google Sheets tidak valid. Spreadsheet ID tidak ditemukan.")
    return match.group(1)


def _extract_gid(url: str) -> str | None:
    parsed = urlparse(url)
    query_gid = parse_qs(parsed.query).get("gid", [None])[0]
    if query_gid:
        return str(query_gid)
    fragment_gid = parse_qs(parsed.fragment).get("gid", [None])[0]
    return str(fragment_gid) if fragment_gid else None


def load_google_sheet(
    url: str,
    gid: str | None = None,
    sheet_name: str | None = None,
    timeout: int = 25,
) -> tuple[pd.DataFrame, str]:
    """Membaca Google Sheets publik melalui endpoint ekspor CSV."""

    clean_url = str(url or "").strip()
    if not clean_url:
        raise WeightedProductError("URL Google Sheets wajib diisi.")

    spreadsheet_id = _extract_spreadsheet_id(clean_url)
    resolved_gid = str(gid).strip() if gid not in (None, "") else _extract_gid(clean_url)
    resolved_sheet = str(sheet_name or "").strip()

    if resolved_sheet and not resolved_gid:
        export_url = (
            f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/gviz/tq"
            f"?tqx=out:csv&sheet={quote(resolved_sheet)}"
        )
    else:
        export_url = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/export?format=csv"
        if resolved_gid:
            export_url += f"&gid={quote(resolved_gid)}"

    try:
        response = requests.get(export_url, timeout=timeout)
    except requests.Timeout as exc:
        raise WeightedProductError("Koneksi Google Sheets melewati batas waktu.") from exc
    except requests.RequestException as exc:
        raise WeightedProductError(f"Koneksi ke Google Sheets gagal: {exc}") from exc

    if response.status_code in {401, 403}:
        raise WeightedProductError(
            "Google Sheets tidak dapat diakses. Pastikan spreadsheet dibagikan sebagai publik atau siapa pun yang memiliki tautan."
        )
    if response.status_code == 404:
        raise WeightedProductError("Spreadsheet atau sheet tidak ditemukan.")
    if not response.ok:
        raise WeightedProductError(f"Google Sheets mengembalikan status HTTP {response.status_code}.")

    content_type = response.headers.get("content-type", "").lower()
    content = response.content
    if "text/html" in content_type or content.lstrip().startswith(b"<!DOCTYPE html"):
        raise WeightedProductError(
            "Google Sheets tidak menghasilkan CSV. Periksa hak akses, nama sheet, atau GID yang digunakan."
        )
    if not content.strip():
        raise WeightedProductError("Google Sheets tidak berisi data.")

    try:
        dataframe = pd.read_csv(BytesIO(content))
    except Exception as exc:
        raise WeightedProductError(f"Data Google Sheets tidak dapat dibaca sebagai CSV: {exc}") from exc

    if dataframe.empty:
        raise WeightedProductError("Google Sheets tidak memiliki baris data.")

    source_name = f"Google Sheets ({spreadsheet_id})"
    if resolved_sheet:
        source_name += f" - {resolved_sheet}"
    elif resolved_gid:
        source_name += f" - GID {resolved_gid}"
    return dataframe, source_name


def load_data(source: Any) -> tuple[pd.DataFrame, str]:
    """Membaca sumber DataFrame atau berkas CSV/XLS/XLSX."""

    if isinstance(source, pd.DataFrame):
        if source.empty:
            raise WeightedProductError("Data yang diberikan kosong.")
        return source.copy(), "DataFrame"

    path = Path(str(source or "")).expanduser().resolve()
    if not path.exists() or not path.is_file():
        raise WeightedProductError("Berkas sumber data tidak ditemukan.")

    suffix = path.suffix.lower()
    try:
        if suffix == ".csv":
            try:
                dataframe = pd.read_csv(path)
            except UnicodeDecodeError:
                dataframe = pd.read_csv(path, encoding="latin-1")
        elif suffix in {".xlsx", ".xls"}:
            dataframe = pd.read_excel(path)
        else:
            raise WeightedProductError("Format file harus CSV, XLSX, atau XLS.")
    except WeightedProductError:
        raise
    except Exception as exc:
        raise WeightedProductError(f"File tidak dapat dibaca: {exc}") from exc

    if dataframe.empty:
        raise WeightedProductError("File tidak memiliki baris data.")
    return dataframe, path.name


def _build_alias_lookup(column_aliases: Mapping[str, Sequence[str]]) -> dict[str, str]:
    lookup: dict[str, str] = {}
    for standard_name, aliases in column_aliases.items():
        lookup[_normalize_header(standard_name)] = standard_name
        for alias in aliases:
            lookup[_normalize_header(alias)] = standard_name
    return lookup


def _infer_standard_assessment_column(
    value: Any,
    allowed_standard_names: set[str],
    criterion_keywords: Mapping[str, Sequence[str]] | None = None,
) -> str | None:
    """Mendeteksi kolom Google Forms dari kode alternatif dan isi pertanyaan."""

    normalized = _normalize_header(value)
    alternative_match = re.match(r"^(a\d+)\s*(?:-|_)", normalized)
    if not alternative_match:
        return None

    alternative_code = alternative_match.group(1).upper()
    keywords = criterion_keywords or {
        "C1": ("mudah digunakan", "kemudahan penggunaan"),
        "C2": ("interaktivitas",),
        "C3": ("hemat penggunaan kuota internet", "efisiensi penggunaan data internet"),
        "C4": ("fleksibel digunakan kapan saja", "fleksibilitas waktu"),
        "C5": ("mampu menampung banyak peserta", "kapasitas pengguna"),
    }

    for criterion_code, phrases in keywords.items():
        if any(_normalize_header(phrase) in normalized for phrase in phrases):
            standard_name = f"{alternative_code}_{criterion_code}"
            return standard_name if standard_name in allowed_standard_names else None
    return None


def _map_columns(
    dataframe: pd.DataFrame,
    column_aliases: Mapping[str, Sequence[str]],
    criterion_keywords: Mapping[str, Sequence[str]] | None = None,
) -> tuple[pd.DataFrame, list[str], dict[str, str]]:
    alias_lookup = _build_alias_lookup(column_aliases)
    allowed_standard_names = set(column_aliases.keys())
    rename_map: dict[str, str] = {}
    used_standard_names: set[str] = set()
    unknown_columns: list[str] = []

    for original in dataframe.columns:
        normalized = _normalize_header(original)
        standard = alias_lookup.get(normalized)
        if not standard:
            standard = _infer_standard_assessment_column(
                original, allowed_standard_names, criterion_keywords
            )
        if standard and standard not in used_standard_names:
            rename_map[original] = standard
            used_standard_names.add(standard)
        else:
            unknown_columns.append(str(original).strip())

    return dataframe.rename(columns=rename_map), unknown_columns, {str(k): v for k, v in rename_map.items()}


def _convert_likert(value: Any, mapping: Mapping[str, int]) -> float:
    if pd.isna(value):
        return np.nan
    if isinstance(value, bool):
        return np.nan
    if isinstance(value, (int, float, np.integer, np.floating)):
        try:
            return float(value)
        except (TypeError, ValueError):
            return np.nan

    text = re.sub(r"\s+", " ", str(value).strip().lower())
    if not text:
        return np.nan
    if text in mapping:
        return float(mapping[text])
    try:
        return float(text.replace(",", "."))
    except ValueError:
        return np.nan


def transform_likert_values(
    dataframe: pd.DataFrame,
    config: Any,
) -> pd.DataFrame:
    """Mengubah nilai Likert pada kolom penilaian menjadi angka."""

    transformed = dataframe.copy()
    required_columns = [
        f"{alternative['code']}_{criterion['code']}"
        for alternative in config.ALTERNATIVES
        for criterion in config.CRITERIA
    ]
    for column in required_columns:
        transformed[column] = transformed[column].map(
            lambda value: _convert_likert(value, config.LIKERT_MAPPING)
        )
    return transformed


def clean_questionnaire_data(
    dataframe: pd.DataFrame,
    config: Any,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Memetakan kolom, mentransformasi Likert, dan membuang baris tidak valid."""

    if dataframe.empty:
        raise WeightedProductError("Dataset kuesioner kosong.")

    initial_rows = int(len(dataframe))
    initial_columns = int(len(dataframe.columns))

    mapped, unknown_columns, mapped_columns = _map_columns(
        dataframe.copy(),
        config.COLUMN_ALIASES,
        getattr(config, "CRITERION_KEYWORDS", None),
    )
    required_columns = [
        f"{alternative['code']}_{criterion['code']}"
        for alternative in config.ALTERNATIVES
        for criterion in config.CRITERIA
    ]
    missing_columns = [column for column in required_columns if column not in mapped.columns]
    if missing_columns:
        available = ", ".join(map(str, dataframe.columns))
        raise WeightedProductError(
            "Kolom penilaian belum lengkap. Kolom yang belum ditemukan: "
            + ", ".join(missing_columns)
            + ". Kolom tersedia: "
            + available
        )

    all_empty_mask = mapped.apply(
        lambda row: all(pd.isna(value) or str(value).strip() == "" for value in row),
        axis=1,
    )
    empty_rows = int(all_empty_mask.sum())
    non_empty = mapped.loc[~all_empty_mask].copy()

    duplicate_mask = non_empty.duplicated(keep="first")
    duplicate_rows = int(duplicate_mask.sum())
    deduplicated = non_empty.loc[~duplicate_mask].copy()

    transformed = transform_likert_values(deduplicated, config)
    required_frame = transformed[required_columns]

    missing_value_mask = required_frame.isna().any(axis=1)
    missing_value_rows = int(missing_value_mask.sum())

    outside_range_mask = ((required_frame < 1) | (required_frame > 5)).any(axis=1)
    invalid_value_rows = int((outside_range_mask & ~missing_value_mask).sum())

    finite_mask = required_frame.apply(
        lambda column: column.map(lambda value: bool(np.isfinite(value)) if not pd.isna(value) else False)
    ).all(axis=1)
    non_finite_rows = int((~finite_mask & ~missing_value_mask).sum())

    valid_mask = (~missing_value_mask) & (~outside_range_mask) & finite_mask
    clean = transformed.loc[valid_mask].copy().reset_index(drop=True)

    if clean.empty:
        raise WeightedProductError("Tidak ada responden valid setelah preprocessing data.")

    clean[required_columns] = clean[required_columns].astype(float)
    valid_rows = int(len(clean))
    removed_rows = initial_rows - valid_rows
    valid_percentage = (valid_rows / initial_rows * 100.0) if initial_rows else 0.0

    summary = {
        "initial_rows": initial_rows,
        "empty_rows": empty_rows,
        "duplicate_rows": duplicate_rows,
        "missing_value_rows": missing_value_rows,
        "invalid_value_rows": invalid_value_rows,
        "non_finite_rows": non_finite_rows,
        "valid_rows": valid_rows,
        "removed_rows": removed_rows,
        "initial_columns": initial_columns,
        "assessment_columns": len(required_columns),
        "final_rows": valid_rows,
        "valid_percentage": valid_percentage,
        "unknown_columns": unknown_columns,
        "mapped_columns": mapped_columns,
        "required_columns": required_columns,
    }
    return transformed.reset_index(drop=True), clean, summary


def build_decision_matrix(
    dataframe: pd.DataFrame,
    alternatives: Sequence[Mapping[str, Any]],
    criteria: Sequence[Mapping[str, Any]],
) -> pd.DataFrame:
    """Menghitung rata-rata x_ij untuk membentuk matriks keputusan.

    RUMUS MATRIKS KEPUTUSAN:
        X = [x_ij]

    Keterangan:
        i = indeks alternatif
        j = indeks kriteria
        x_ij = rata-rata nilai responden untuk alternatif ke-i
               pada kriteria ke-j
    """

    # TAHAP WP 1: Membentuk matriks keputusan X = [x_ij].
    # Setiap baris mewakili satu alternatif dan setiap kolom mewakili satu kriteria.
    records: list[dict[str, Any]] = []
    for alternative in alternatives:
        row: dict[str, Any] = {
            "alternative_code": alternative["code"],
            "alternative_name": alternative["name"],
        }
        for criterion in criteria:
            column = f"{alternative['code']}_{criterion['code']}"
            # Rumus x_ij = jumlah nilai responden / jumlah responden valid.
            # pandas.mean() menghitung rata-rata nilai pada kolom penilaian terkait.
            value = float(dataframe[column].mean())
            if not math.isfinite(value) or value <= 0:
                raise WeightedProductError(
                    f"Nilai matriks {alternative['code']}-{criterion['code']} harus lebih besar dari nol dan bersifat finite."
                )
            row[criterion["code"]] = value
        records.append(row)

    matrix = pd.DataFrame(records).set_index("alternative_code")
    return matrix


def normalize_weights(initial_weights: Mapping[str, float]) -> dict[str, float]:
    """Menormalisasi bobot hingga totalnya sama dengan satu.

    RUMUS NORMALISASI BOBOT:
        W_j = w_j / sum(w_j)

    Keterangan:
        w_j = bobot awal kriteria ke-j
        W_j = bobot normalisasi kriteria ke-j
    """

    # TAHAP WP 2: Memastikan bobot awal valid sebelum dinormalisasi.
    if not initial_weights:
        raise WeightedProductError("Bobot kriteria belum diberikan.")

    validated: dict[str, float] = {}
    for code, value in initial_weights.items():
        try:
            numeric = float(value)
        except (TypeError, ValueError) as exc:
            raise WeightedProductError(f"Bobot {code} harus berupa angka.") from exc
        if not math.isfinite(numeric) or numeric <= 0:
            raise WeightedProductError(f"Bobot {code} harus lebih besar dari nol dan bersifat finite.")
        validated[str(code)] = numeric

    # Penyebut rumus normalisasi: sum(w_j), yaitu jumlah seluruh bobot awal.
    total_weight = float(sum(validated.values()))
    if not math.isfinite(total_weight) or total_weight <= 0:
        raise WeightedProductError("Total bobot awal harus lebih besar dari nol.")

    # Implementasi langsung rumus W_j = w_j / sum(w_j).
    # Setelah langkah ini, jumlah seluruh bobot normalisasi harus mendekati 1.
    normalized = {code: value / total_weight for code, value in validated.items()}
    if not all(math.isfinite(value) for value in normalized.values()):
        raise WeightedProductError("Normalisasi bobot menghasilkan nilai tidak valid.")
    return normalized


def adjust_weights(
    normalized_weights: Mapping[str, float],
    criteria: Sequence[Mapping[str, Any]],
) -> dict[str, float]:
    """Memberi tanda positif pada benefit dan negatif pada cost.

    ATURAN PENYESUAIAN BOBOT:
        Benefit -> +W_j
        Cost    -> -W_j

    Tanda bobot ini dipakai sebagai pangkat pada perhitungan vektor S.
    """

    # TAHAP WP 3: Menyesuaikan tanda bobot sesuai jenis atribut.
    adjusted: dict[str, float] = {}
    for criterion in criteria:
        code = str(criterion["code"])
        if code not in normalized_weights:
            raise WeightedProductError(f"Bobot normalisasi {code} tidak ditemukan.")
        value = float(normalized_weights[code])
        attribute = str(criterion["attribute"]).lower()
        if attribute == "cost":
            # Atribut cost: semakin kecil nilainya semakin baik,
            # sehingga bobot dipakai sebagai pangkat negatif.
            adjusted[code] = -abs(value)
        elif attribute == "benefit":
            # Atribut benefit: semakin besar nilainya semakin baik,
            # sehingga bobot tetap menjadi pangkat positif.
            adjusted[code] = abs(value)
        else:
            raise WeightedProductError(f"Jenis atribut {code} harus benefit atau cost.")
    return adjusted


def calculate_s_vectors(
    decision_matrix: pd.DataFrame,
    adjusted_weights: Mapping[str, float],
) -> dict[str, float]:
    """Menghitung vektor S dengan pendekatan logaritmik yang stabil.

    RUMUS VEKTOR S:
        S_i = product(x_ij ** W_j)

    Implementasi memakai identitas logaritma:
        ln(S_i) = sum(W_j * ln(x_ij))
        S_i = exp(ln(S_i))

    Hasilnya sama secara matematis dengan perkalian langsung, tetapi lebih
    stabil untuk mencegah overflow atau underflow ketika nilai sangat besar
    atau sangat kecil.
    """

    # TAHAP WP 4: Menghitung nilai vektor S untuk setiap alternatif.
    values: dict[str, float] = {}
    criterion_codes = list(adjusted_weights.keys())

    for alternative_code, row in decision_matrix.iterrows():
        log_s = 0.0
        for criterion_code in criterion_codes:
            value = float(row[criterion_code])
            weight = float(adjusted_weights[criterion_code])
            if not math.isfinite(value) or value <= 0:
                raise WeightedProductError("Semua nilai matriks keputusan harus lebih besar dari nol.")
            if not math.isfinite(weight):
                raise WeightedProductError("Bobot yang disesuaikan tidak valid.")
            # Bagian ini setara dengan menghitung x_ij ** W_j,
            # tetapi dilakukan dalam ruang logaritma:
            # ln(x_ij ** W_j) = W_j * ln(x_ij).
            log_s += weight * math.log(value)
        # Mengembalikan hasil dari ruang logaritma:
        # S_i = exp(sum(W_j * ln(x_ij))).
        s_value = math.exp(log_s)
        if not math.isfinite(s_value) or s_value <= 0:
            raise WeightedProductError("Perhitungan vektor S menghasilkan nilai tidak valid.")
        values[str(alternative_code)] = s_value
    return values


def calculate_v_vectors(s_values: Mapping[str, float]) -> dict[str, float]:
    """Menghitung nilai preferensi relatif.

    RUMUS VEKTOR V:
        V_i = S_i / sum(S_i)

    Nilai V dipakai sebagai nilai preferensi akhir. Jumlah seluruh nilai V
    harus mendekati 1.
    """

    # TAHAP WP 5: Menghitung penyebut sum(S_i).
    total_s = float(sum(float(value) for value in s_values.values()))
    if not math.isfinite(total_s) or total_s <= 0:
        raise WeightedProductError("Total nilai vektor S harus lebih besar dari nol.")

    # Implementasi langsung rumus V_i = S_i / sum(S_i).
    v_values = {code: float(value) / total_s for code, value in s_values.items()}
    if not all(math.isfinite(value) and 0 <= value <= 1 for value in v_values.values()):
        raise WeightedProductError("Perhitungan vektor V menghasilkan nilai tidak valid.")
    return v_values


def rank_alternatives(
    v_values: Mapping[str, float],
    alternatives: Sequence[Mapping[str, Any]],
) -> list[tuple[str, float]]:
    """Mengurutkan alternatif dari nilai V terbesar dengan tie-break kode.

    ATURAN PEMERINGKATAN:
        Nilai V terbesar = peringkat pertama.

    Jika nilai V sama, kode alternatif digunakan secara ascending agar hasil
    tetap konsisten.
    """

    # TAHAP WP 6: Memastikan semua alternatif memiliki nilai V.
    known_codes = {str(item["code"]) for item in alternatives}
    missing = known_codes.difference(v_values.keys())
    if missing:
        raise WeightedProductError("Nilai V belum tersedia untuk: " + ", ".join(sorted(missing)))
    # Tanda minus pada nilai V membuat pengurutan dilakukan dari terbesar
    # ke terkecil. Kode alternatif menjadi tie-break ketika nilai V sama.
    return sorted(v_values.items(), key=lambda item: (-float(item[1]), str(item[0])))


def _validate_complete_result(
    decision_matrix: pd.DataFrame,
    normalized: Mapping[str, float],
    adjusted: Mapping[str, float],
    s_values: Mapping[str, float],
    v_values: Mapping[str, float],
    ranking: Sequence[tuple[str, float]],
    alternatives: Sequence[Mapping[str, Any]],
    criteria: Sequence[Mapping[str, Any]],
) -> dict[str, bool]:
    matrix_values = decision_matrix[[item["code"] for item in criteria]].to_numpy(dtype=float)
    # Validasi hasil rumus normalisasi bobot: sum(W_j) harus mendekati 1.
    weight_valid = math.isclose(sum(normalized.values()), 1.0, rel_tol=0.0, abs_tol=1e-9)

    # Validasi hasil rumus preferensi: sum(V_i) harus mendekati 1.
    v_valid = math.isclose(sum(v_values.values()), 1.0, rel_tol=0.0, abs_tol=1e-9)
    matrix_valid = bool(np.isfinite(matrix_values).all() and (matrix_values > 0).all())
    s_valid = all(math.isfinite(value) and value > 0 for value in s_values.values())
    v_range_valid = all(math.isfinite(value) and 0 <= value <= 1 for value in v_values.values())
    alternative_count_valid = len(v_values) == len(alternatives)
    criterion_count_valid = decision_matrix[[item["code"] for item in criteria]].shape[1] == len(criteria)
    finite_valid = all(
        math.isfinite(value)
        for collection in (normalized.values(), adjusted.values(), s_values.values(), v_values.values())
        for value in collection
    )
    ranking_valid = bool(ranking and ranking[0][1] == max(v_values.values()))
    cost_weight_valid = all(
        adjusted[item["code"]] < 0 if item["attribute"] == "cost" else adjusted[item["code"]] > 0
        for item in criteria
    )
    return {
        "weight_valid": weight_valid,
        "v_valid": v_valid,
        "matrix_valid": matrix_valid,
        "s_valid": s_valid,
        "v_range_valid": v_range_valid,
        "alternative_count_valid": alternative_count_valid,
        "criterion_count_valid": criterion_count_valid,
        "finite_valid": finite_valid,
        "ranking_valid": ranking_valid,
        "cost_weight_valid": cost_weight_valid,
        "process_valid": all(
            [
                weight_valid,
                v_valid,
                matrix_valid,
                s_valid,
                v_range_valid,
                alternative_count_valid,
                criterion_count_valid,
                finite_valid,
                ranking_valid,
                cost_weight_valid,
            ]
        ),
    }


def run_weighted_product(
    source: Any,
    initial_weights: Mapping[str, float],
    config: Any,
    *,
    source_name: str | None = None,
) -> WeightedProductResult:
    """Menjalankan preprocessing hingga pemeringkatan Weighted Product.

    URUTAN PROSES:
        1. Preprocessing data responden
        2. Pembentukan matriks keputusan X
        3. Normalisasi bobot W_j
        4. Penyesuaian bobot benefit dan cost
        5. Perhitungan vektor S_i
        6. Perhitungan vektor V_i
        7. Pemeringkatan alternatif
    """

    started_at = datetime.now()
    if isinstance(source, tuple) and len(source) == 2 and isinstance(source[0], pd.DataFrame):
        raw_dataframe = source[0].copy()
        detected_source_name = str(source[1])
    else:
        raw_dataframe, detected_source_name = load_data(source)
    final_source_name = source_name or detected_source_name

    required_weight_codes = [criterion["code"] for criterion in config.CRITERIA]
    provided_codes = set(initial_weights.keys())
    missing_weights = [code for code in required_weight_codes if code not in provided_codes]
    if missing_weights:
        raise WeightedProductError("Bobot belum lengkap untuk: " + ", ".join(missing_weights))
    weights = {code: float(initial_weights[code]) for code in required_weight_codes}

    # PREPROCESSING: Membersihkan data dan mengubah jawaban Likert menjadi angka.
    transformed, clean, cleaning_summary = clean_questionnaire_data(raw_dataframe, config)

    # RUMUS 1: Pembentukan matriks keputusan X = [x_ij].
    decision_matrix = build_decision_matrix(clean, config.ALTERNATIVES, config.CRITERIA)

    # RUMUS 2: Normalisasi bobot W_j = w_j / sum(w_j).
    normalized = normalize_weights(weights)

    # ATURAN ATRIBUT: Benefit positif, cost negatif.
    adjusted = adjust_weights(normalized, config.CRITERIA)

    # RUMUS 3: Vektor S_i = product(x_ij ** W_j).
    s_values = calculate_s_vectors(decision_matrix, adjusted)

    # RUMUS 4: Vektor V_i = S_i / sum(S_i).
    v_values = calculate_v_vectors(s_values)

    # PEMERINGKATAN: Nilai V terbesar menjadi peringkat pertama.
    ranking = rank_alternatives(v_values, config.ALTERNATIVES)

    alternative_lookup = {item["code"]: item["name"] for item in config.ALTERNATIVES}
    criterion_lookup = {item["code"]: item for item in config.CRITERIA}
    total_weight = sum(weights.values())
    # Ekspresi ini hanya digunakan untuk menampilkan langkah perhitungan
    # normalisasi bobot pada tabel web dan laporan PDF.
    weight_expression = " + ".join(_format_plain_number(weights[code]) for code in required_weight_codes)

    decision_records: list[dict[str, Any]] = []
    for alternative in config.ALTERNATIVES:
        code = alternative["code"]
        row = {
            "alternative_code": code,
            "alternative_name": alternative["name"],
        }
        for criterion in config.CRITERIA:
            row[criterion["code"]] = float(decision_matrix.loc[code, criterion["code"]])
        decision_records.append(row)

    weight_records = [
        {
            "criterion_code": criterion["code"],
            "criterion_name": criterion["name"],
            "initial_weight": weights[criterion["code"]],
        }
        for criterion in config.CRITERIA
    ]

    normalized_records = [
        {
            "criterion_code": criterion["code"],
            "criterion_name": criterion["name"],
            "initial_weight": weights[criterion["code"]],
            "calculation": (
                f"{_format_plain_number(weights[criterion['code']])} / "
                f"({weight_expression}) = {normalized[criterion['code']]:.10f}"
            ),
            "normalized_weight": normalized[criterion["code"]],
        }
        for criterion in config.CRITERIA
    ]

    adjusted_records = [
        {
            "criterion_code": criterion["code"],
            "criterion_name": criterion["name"],
            "attribute": criterion["attribute"].title(),
            "reason": criterion["reason"],
            "normalized_weight": normalized[criterion["code"]],
            "adjusted_weight": adjusted[criterion["code"]],
        }
        for criterion in config.CRITERIA
    ]

    # Menyusun teks langkah perhitungan S_i untuk ditampilkan pada web/laporan.
    # Perhitungan sebenarnya telah dilakukan di calculate_s_vectors().
    s_records: list[dict[str, Any]] = []
    for alternative in config.ALTERNATIVES:
        code = alternative["code"]
        terms = [
            f"({decision_matrix.loc[code, criterion['code']]:.10f}^{adjusted[criterion['code']]:.10f})"
            for criterion in config.CRITERIA
        ]
        s_records.append(
            {
                "alternative_code": code,
                "alternative_name": alternative["name"],
                "calculation": f"S{code[1:]} = " + " × ".join(terms),
                "s_value": s_values[code],
            }
        )

    # Total S digunakan sebagai penyebut pada rumus V_i = S_i / sum(S_i).
    total_s = sum(s_values.values())
    v_records = [
        {
            "alternative_code": alternative["code"],
            "alternative_name": alternative["name"],
            "s_value": s_values[alternative["code"]],
            "total_s": total_s,
            "calculation": (
                f"V{alternative['code'][1:]} = {s_values[alternative['code']]:.10f} / "
                f"{total_s:.10f} = {v_values[alternative['code']]:.10f}"
            ),
            "v_value": v_values[alternative["code"]],
        }
        for alternative in config.ALTERNATIVES
    ]

    ranking_records = [
        {
            "rank": position,
            "alternative_code": code,
            "alternative_name": alternative_lookup[code],
            "s_value": s_values[code],
            "v_value": value,
            "recommendation": "Metode Pembelajaran Online Terbaik" if position == 1 else "Alternatif Pembanding",
        }
        for position, (code, value) in enumerate(ranking, start=1)
    ]

    validations = _validate_complete_result(
        decision_matrix,
        normalized,
        adjusted,
        s_values,
        v_values,
        ranking,
        config.ALTERNATIVES,
        config.CRITERIA,
    )
    best_code, best_v = ranking[0]
    finished_at = datetime.now()
    elapsed_seconds = (finished_at - started_at).total_seconds()

    cleaning_summary.update(
        {
            "source_name": final_source_name,
            "processed_at": finished_at.isoformat(timespec="seconds"),
            "processing_seconds": elapsed_seconds,
        }
    )

    matrix_chart_datasets = [
        {
            "code": alternative["code"],
            "label": alternative["name"],
            "data": [
                float(decision_matrix.loc[alternative["code"], criterion["code"]])
                for criterion in config.CRITERIA
            ],
        }
        for alternative in config.ALTERNATIVES
    ]

    analysis = {
        "initial_rows": cleaning_summary["initial_rows"],
        "valid_rows": cleaning_summary["valid_rows"],
        "alternative_count": len(config.ALTERNATIVES),
        "criterion_count": len(config.CRITERIA),
        "benefit_count": sum(1 for item in config.CRITERIA if item["attribute"] == "benefit"),
        "cost_count": sum(1 for item in config.CRITERIA if item["attribute"] == "cost"),
        "total_initial_weight": total_weight,
        "total_normalized_weight": sum(normalized.values()),
        "total_s": total_s,
        "total_v": sum(v_values.values()),
        "best_alternative_code": best_code,
        "best_alternative_name": alternative_lookup[best_code],
        "best_s_value": s_values[best_code],
        "best_v_value": best_v,
        "source_name": final_source_name,
        "processed_at": finished_at.isoformat(timespec="seconds"),
        "processing_seconds": elapsed_seconds,
        "validations": validations,
        "criterion_labels": [f"{item['code']} - {item['name']}" for item in config.CRITERIA],
        "criterion_codes": [item["code"] for item in config.CRITERIA],
        "matrix_chart_datasets": matrix_chart_datasets,
        "ranking_chart_labels": [alternative_lookup[code] for code, _ in ranking],
        "ranking_chart_values": [value for _, value in ranking],
        "ranking_chart_codes": [code for code, _ in ranking],
        "unknown_columns": cleaning_summary["unknown_columns"],
        "criterion_attributes": {
            code: criterion_lookup[code]["attribute"] for code in criterion_lookup
        },
    }

    preview_limit = int(getattr(config, "PREVIEW_ROW_LIMIT", 5000))
    return WeightedProductResult(
        source_name=final_source_name,
        raw_records=_records(raw_dataframe, preview_limit),
        transformed_records=_records(transformed, preview_limit),
        clean_records=_records(clean, preview_limit),
        cleaning_summary=cleaning_summary,
        alternatives=[dict(item) for item in config.ALTERNATIVES],
        criteria=[dict(item) for item in config.CRITERIA],
        decision_matrix_records=decision_records,
        weight_records=weight_records,
        normalized_weight_records=normalized_records,
        adjusted_weight_records=adjusted_records,
        s_records=s_records,
        v_records=v_records,
        ranking_records=ranking_records,
        analysis=analysis,
    )


def _format_plain_number(value: float) -> str:
    numeric = float(value)
    if numeric.is_integer():
        return str(int(numeric))
    return f"{numeric:.10f}".rstrip("0").rstrip(".")
