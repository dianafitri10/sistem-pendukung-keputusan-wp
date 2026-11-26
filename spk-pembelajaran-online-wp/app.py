"""Aplikasi Flask Sistem Pendukung Keputusan Metode Pembelajaran Online."""

from __future__ import annotations

import json
import math
import os
import re
import secrets
import time
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from functools import wraps
from io import BytesIO
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urljoin

import pandas as pd
from flask import (
    Flask,
    Response,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from config import Config
from pdf_reports import create_pdf_report
from wp_engine import (
    WeightedProductError,
    WeightedProductResult,
    load_google_sheet,
    run_weighted_product,
)


app = Flask(__name__)
app.config.from_object(Config)
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
os.makedirs(app.config["DATA_DIR"], exist_ok=True)

NAME_PATTERN = re.compile(r"^[A-Za-z0-9 ]+$")
UPPERCASE_PATTERN = re.compile(r"[A-Z]")
LOWERCASE_PATTERN = re.compile(r"[a-z]")
DIGIT_PATTERN = re.compile(r"\d")
SYMBOL_PATTERN = re.compile(r"[^A-Za-z0-9]")
WHITESPACE_PATTERN = re.compile(r"\s")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
WHATSAPP_PATTERN = re.compile(r"^\d+$")


def cleanup_old_uploads(upload_folder: str, max_age_hours: int = 24) -> None:
    """Menghapus file unggahan yang lebih tua dari batas waktu."""

    now = time.time()
    max_age_seconds = max_age_hours * 3600
    try:
        filenames = os.listdir(upload_folder)
    except OSError:
        return

    for filename in filenames:
        file_path = os.path.join(upload_folder, filename)
        try:
            if os.path.isfile(file_path) and now - os.path.getmtime(file_path) > max_age_seconds:
                os.remove(file_path)
        except OSError:
            continue


def normalize_spaces(value: Any) -> str:
    return " ".join(str(value or "").strip().split())


def format_number_id(value: Any, decimals: int | None = None) -> str:
    """Memformat angka menggunakan tanda Indonesia tanpa mengubah nilai asli."""

    if value is None:
        return "-"
    if isinstance(value, str):
        return value
    try:
        numeric = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return str(value)

    if decimals is None:
        decimals = 0 if numeric == numeric.to_integral_value() else 6
    quantizer = Decimal("1") if decimals == 0 else Decimal("1." + ("0" * decimals))
    rounded = numeric.quantize(quantizer, rounding=ROUND_HALF_UP)
    rendered = f"{rounded:,.{decimals}f}"
    rendered = rendered.replace(",", "X").replace(".", ",").replace("X", ".")
    if decimals > 0:
        rendered = rendered.rstrip("0").rstrip(",")
    return rendered


@app.template_filter("idnum")
def idnum_filter(value: Any) -> str:
    return format_number_id(value)


@app.template_filter("idnum4")
def idnum4_filter(value: Any) -> str:
    return format_number_id(value, 4)


@app.template_filter("idnum6")
def idnum6_filter(value: Any) -> str:
    return format_number_id(value, 6)


@app.template_filter("idnum10")
def idnum10_filter(value: Any) -> str:
    return format_number_id(value, 10)


@app.template_filter("iddate")
def iddate_filter(value: Any) -> str:
    if value is None:
        return "-"
    try:
        timestamp = pd.Timestamp(value)
    except Exception:
        return str(value)
    months = {
        1: "Januari",
        2: "Februari",
        3: "Maret",
        4: "April",
        5: "Mei",
        6: "Juni",
        7: "Juli",
        8: "Agustus",
        9: "September",
        10: "Oktober",
        11: "November",
        12: "Desember",
    }
    return f"{timestamp.day:02d} {months[timestamp.month]} {timestamp.year}"


@app.context_processor
def inject_template_context() -> dict[str, Any]:
    return {
        "current_user_name": session.get("user_full_name"),
        "is_logged_in": bool(session.get("user_id")),
    }


def load_users() -> list[dict[str, Any]]:
    path = app.config["USERS_DATA_FILE"]
    if not os.path.exists(path):
        save_users([])
        return []
    try:
        with open(path, "r", encoding="utf-8") as file_obj:
            data = json.load(file_obj)
    except (OSError, json.JSONDecodeError):
        return []
    return data if isinstance(data, list) else []


def save_users(users: list[dict[str, Any]]) -> None:
    path = app.config["USERS_DATA_FILE"]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temporary_path = f"{path}.tmp"
    with open(temporary_path, "w", encoding="utf-8") as file_obj:
        json.dump(users, file_obj, indent=2, ensure_ascii=False)
    os.replace(temporary_path, path)


def find_user_by_email(email: str) -> dict[str, Any] | None:
    key = email.strip().lower()
    return next((user for user in load_users() if user.get("email", "").strip().lower() == key), None)


def find_user_by_full_name(full_name: str) -> dict[str, Any] | None:
    key = normalize_spaces(full_name).lower()
    return next((user for user in load_users() if normalize_spaces(user.get("full_name", "")).lower() == key), None)


def find_user_by_reset_token(token: str) -> tuple[list[dict[str, Any]], int | None, dict[str, Any] | None]:
    users = load_users()
    for index, user in enumerate(users):
        if secrets.compare_digest(str(user.get("reset_token") or ""), str(token or "")):
            return users, index, user
    return users, None, None


def validate_full_name(full_name: str) -> str | None:
    value = normalize_spaces(full_name)
    if not value:
        return "Nama lengkap wajib diisi."
    if not NAME_PATTERN.fullmatch(value):
        return "Nama lengkap hanya boleh berisi huruf, angka, dan spasi."
    return None


def validate_email(email: str) -> str | None:
    value = email.strip().lower()
    if not value:
        return "Email wajib diisi."
    if not EMAIL_PATTERN.fullmatch(value):
        return "Email harus menggunakan format yang valid."
    return None


def validate_whatsapp(whatsapp: str) -> str | None:
    value = whatsapp.strip()
    if not value:
        return "Nomor WhatsApp wajib diisi."
    if not WHATSAPP_PATTERN.fullmatch(value):
        return "Nomor WhatsApp hanya boleh berisi angka."
    if len(value) < 10:
        return "Nomor WhatsApp minimal 10 digit."
    return None


def get_password_checks(password: str) -> dict[str, bool]:
    return {
        "min_length": len(password) >= 7,
        "uppercase": bool(UPPERCASE_PATTERN.search(password)),
        "lowercase": bool(LOWERCASE_PATTERN.search(password)),
        "digit": bool(DIGIT_PATTERN.search(password)),
        "symbol": bool(SYMBOL_PATTERN.search(password)),
        "no_space": not bool(WHITESPACE_PATTERN.search(password)),
    }


def validate_password(password: str) -> str | None:
    if all(get_password_checks(password).values()):
        return None
    return (
        "Kata sandi harus minimal 7 karakter, memiliki huruf besar, huruf kecil, angka, simbol, dan tanpa spasi."
    )


def login_required(view_function: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(view_function)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        if not session.get("user_id"):
            flash("Silakan masuk terlebih dahulu.", "danger")
            return redirect(url_for("login"))
        return view_function(*args, **kwargs)

    return wrapper


def is_login_locked() -> tuple[bool, datetime | None]:
    text = session.get("login_locked_until")
    if not text:
        return False, None
    try:
        locked_until = datetime.fromisoformat(text)
    except ValueError:
        session.pop("login_locked_until", None)
        return False, None
    if datetime.utcnow() >= locked_until:
        session.pop("login_locked_until", None)
        session.pop("login_failed_attempts", None)
        return False, None
    return True, locked_until


def register_failed_login_attempt() -> datetime | None:
    attempts = int(session.get("login_failed_attempts", 0)) + 1
    session["login_failed_attempts"] = attempts
    if attempts >= app.config["LOGIN_MAX_ATTEMPTS"]:
        locked_until = datetime.utcnow() + timedelta(minutes=app.config["LOGIN_LOCK_MINUTES"])
        session["login_locked_until"] = locked_until.isoformat()
        session["login_failed_attempts"] = 0
        return locked_until
    return None


def reset_failed_login_attempts() -> None:
    session.pop("login_failed_attempts", None)
    session.pop("login_locked_until", None)


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in app.config["ALLOWED_EXTENSIONS"]


def parse_weights(form: Any) -> dict[str, float]:
    weights: dict[str, float] = {}
    for criterion in Config.CRITERIA:
        code = criterion["code"]
        raw_value = str(form.get(f"weight_{code}", "")).strip().replace(",", ".")
        if not raw_value:
            raise WeightedProductError(f"Bobot {code} wajib diisi.")
        try:
            value = float(raw_value)
        except ValueError as exc:
            raise WeightedProductError(f"Bobot {code} harus berupa angka.") from exc
        if not math.isfinite(value) or value <= 0:
            raise WeightedProductError(f"Bobot {code} harus lebih besar dari nol.")
        weights[code] = value
    return weights


def clear_result_session() -> None:
    for key in (
        "last_source_type",
        "last_google_sheet_url",
        "last_sheet_name",
        "last_sheet_gid",
        "last_uploaded_file",
        "last_initial_weights",
        "last_result_timestamp",
    ):
        session.pop(key, None)


def build_result_from_session() -> WeightedProductResult | None:
    source_type = session.get("last_source_type")
    weights = session.get("last_initial_weights")
    if not source_type or not isinstance(weights, dict):
        return None

    if source_type == "google_sheet":
        url = session.get("last_google_sheet_url")
        if not url:
            return None
        dataframe, source_name = load_google_sheet(
            url,
            gid=session.get("last_sheet_gid"),
            sheet_name=session.get("last_sheet_name"),
            timeout=app.config["REQUEST_TIMEOUT"],
        )
        return run_weighted_product((dataframe, source_name), weights, Config)

    if source_type == "upload":
        filename = session.get("last_uploaded_file")
        if not filename:
            return None
        safe_name = os.path.basename(str(filename))
        file_path = os.path.join(app.config["UPLOAD_FOLDER"], safe_name)
        if not os.path.isfile(file_path):
            raise WeightedProductError("File unggahan terakhir tidak ditemukan. Silakan unggah kembali data.")
        return run_weighted_product(file_path, weights, Config)

    return None


def result_to_preprocessing_dataframe(result: WeightedProductResult) -> pd.DataFrame:
    return pd.DataFrame(result.clean_records)


def result_to_calculation_sections(result: WeightedProductResult) -> dict[str, pd.DataFrame]:
    alternatives = pd.DataFrame(result.alternatives).rename(
        columns={"code": "Kode Alternatif", "name": "Nama Alternatif"}
    )
    criteria = pd.DataFrame(result.criteria).rename(
        columns={
            "code": "Kode Kriteria",
            "name": "Nama Kriteria",
            "attribute": "Jenis Atribut",
            "reason": "Alasan",
        }
    )
    decision_matrix = pd.DataFrame(result.decision_matrix_records).rename(
        columns={"alternative_code": "Kode Alternatif", "alternative_name": "Nama Alternatif"}
    )
    weights = pd.DataFrame(result.weight_records).rename(
        columns={
            "criterion_code": "Kode Kriteria",
            "criterion_name": "Nama Kriteria",
            "initial_weight": "Bobot Awal",
        }
    )
    normalized = pd.DataFrame(result.normalized_weight_records).rename(
        columns={
            "criterion_code": "Kode Kriteria",
            "criterion_name": "Nama Kriteria",
            "initial_weight": "Bobot Awal",
            "calculation": "Perhitungan",
            "normalized_weight": "Bobot Normalisasi",
        }
    )
    adjusted = pd.DataFrame(result.adjusted_weight_records).rename(
        columns={
            "criterion_code": "Kode Kriteria",
            "criterion_name": "Nama Kriteria",
            "attribute": "Jenis Atribut",
            "reason": "Alasan",
            "normalized_weight": "Bobot Normalisasi",
            "adjusted_weight": "Bobot Disesuaikan",
        }
    )
    s_frame = pd.DataFrame(result.s_records).rename(
        columns={
            "alternative_code": "Kode Alternatif",
            "alternative_name": "Nama Alternatif",
            "calculation": "Perhitungan Vektor S",
            "s_value": "Nilai S",
        }
    )
    v_frame = pd.DataFrame(result.v_records).rename(
        columns={
            "alternative_code": "Kode Alternatif",
            "alternative_name": "Nama Alternatif",
            "s_value": "Nilai S",
            "total_s": "Total S",
            "calculation": "Perhitungan Vektor V",
            "v_value": "Nilai V",
        }
    )
    ranking = pd.DataFrame(result.ranking_records).rename(
        columns={
            "rank": "Peringkat",
            "alternative_code": "Kode Alternatif",
            "alternative_name": "Nama Alternatif",
            "s_value": "Nilai S",
            "v_value": "Nilai V",
            "recommendation": "Rekomendasi",
        }
    )
    return {
        "Alternatif": alternatives,
        "Kriteria": criteria,
        "Bobot Awal": weights,
        "Matriks Keputusan": decision_matrix,
        "Normalisasi Bobot": normalized,
        "Penyesuaian Bobot": adjusted,
        "Vektor S": s_frame,
        "Vektor V": v_frame,
        "Pemeringkatan": ranking,
    }


def build_combined_calculation_csv(result: WeightedProductResult) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for section, dataframe in result_to_calculation_sections(result).items():
        frame = dataframe.copy()
        frame.insert(0, "Bagian", section)
        frames.append(frame)
    return pd.concat(frames, ignore_index=True, sort=False).fillna("")


def export_dataframe(dataframe: pd.DataFrame, filename: str, file_type: str) -> Response:
    buffer = BytesIO()
    if file_type == "csv":
        buffer.write(dataframe.to_csv(index=False).encode("utf-8-sig"))
        buffer.seek(0)
        return send_file(buffer, as_attachment=True, download_name=filename, mimetype="text/csv")
    if file_type == "xlsx":
        with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
            dataframe.to_excel(writer, index=False, sheet_name="Laporan")
        buffer.seek(0)
        return send_file(
            buffer,
            as_attachment=True,
            download_name=filename,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    raise WeightedProductError("Format ekspor tidak didukung.")


def export_calculation_xlsx(result: WeightedProductResult) -> Response:
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for sheet_name, dataframe in result_to_calculation_sections(result).items():
            safe_sheet = sheet_name[:31]
            dataframe.to_excel(writer, index=False, sheet_name=safe_sheet)
            worksheet = writer.book[safe_sheet]
            worksheet.freeze_panes = "A2"
            for column_cells in worksheet.columns:
                maximum = max(len(str(cell.value or "")) for cell in column_cells)
                worksheet.column_dimensions[column_cells[0].column_letter].width = min(maximum + 2, 60)
    buffer.seek(0)
    return send_file(
        buffer,
        as_attachment=True,
        download_name="laporan_perhitungan_weighted_product.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@app.route("/login", methods=["GET", "POST"])
def login() -> Any:
    if session.get("user_id"):
        return redirect(url_for("index"))

    form_data = {"full_name": ""}
    if request.method == "POST":
        form_data["full_name"] = normalize_spaces(request.form.get("full_name", ""))
        password = request.form.get("password", "")

        locked, locked_until = is_login_locked()
        if locked:
            flash(
                f"Percobaan masuk dikunci sementara. Coba kembali setelah {locked_until.strftime('%H:%M:%S')} UTC.",
                "danger",
            )
            return render_template("login.html", form_data=form_data)

        errors = [validate_full_name(form_data["full_name"]), validate_password(password)]
        errors = [message for message in errors if message]
        if errors:
            for message in errors:
                flash(message, "danger")
            return render_template("login.html", form_data=form_data)

        user = find_user_by_full_name(form_data["full_name"])
        if not user or not check_password_hash(user.get("password_hash", ""), password):
            locked_until = register_failed_login_attempt()
            if locked_until:
                flash("Batas percobaan masuk tercapai. Akun dikunci selama 5 menit pada sesi ini.", "danger")
            else:
                remaining = app.config["LOGIN_MAX_ATTEMPTS"] - int(session.get("login_failed_attempts", 0))
                flash(f"Nama lengkap atau kata sandi salah. Sisa percobaan: {remaining}.", "danger")
            return render_template("login.html", form_data=form_data)

        reset_failed_login_attempts()
        session.clear()
        session.permanent = bool(request.form.get("remember_me"))
        session["user_id"] = user["id"]
        session["user_full_name"] = user["full_name"]
        flash(f"Selamat datang, {user['full_name']}.", "success")
        return redirect(url_for("index"))

    return render_template("login.html", form_data=form_data)


@app.route("/register", methods=["GET", "POST"])
def register() -> Any:
    if session.get("user_id"):
        return redirect(url_for("index"))

    form_data = {"full_name": "", "email": "", "whatsapp": ""}
    if request.method == "POST":
        form_data = {
            "full_name": normalize_spaces(request.form.get("full_name", "")),
            "email": request.form.get("email", "").strip().lower(),
            "whatsapp": request.form.get("whatsapp", "").strip(),
        }
        password = request.form.get("password", "")
        confirmation = request.form.get("confirm_password", "")
        errors = [
            validate_full_name(form_data["full_name"]),
            validate_email(form_data["email"]),
            validate_whatsapp(form_data["whatsapp"]),
            validate_password(password),
        ]
        errors = [message for message in errors if message]
        if password != confirmation:
            errors.append("Konfirmasi kata sandi harus sama dengan kata sandi.")
        if find_user_by_email(form_data["email"]):
            errors.append("Email sudah terdaftar.")
        if find_user_by_full_name(form_data["full_name"]):
            errors.append("Nama lengkap sudah digunakan.")

        if errors:
            for message in errors:
                flash(message, "danger")
            return render_template("register.html", form_data=form_data)

        users = load_users()
        users.append(
            {
                "id": uuid.uuid4().hex,
                "full_name": form_data["full_name"],
                "email": form_data["email"],
                "whatsapp": form_data["whatsapp"],
                "password_hash": generate_password_hash(password),
                "created_at": datetime.utcnow().isoformat(),
                "reset_token": None,
                "reset_expires_at": None,
            }
        )
        save_users(users)
        flash("Pendaftaran berhasil. Silakan masuk menggunakan akun yang baru dibuat.", "success")
        return redirect(url_for("login"))

    return render_template("register.html", form_data=form_data)


@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password() -> Any:
    if session.get("user_id"):
        return redirect(url_for("index"))

    reset_link = None
    submitted_email = ""
    if request.method == "POST":
        submitted_email = request.form.get("email", "").strip().lower()
        error = validate_email(submitted_email)
        if error:
            flash(error, "danger")
            return render_template("forgot_password.html", submitted_email=submitted_email, reset_link=None)

        users = load_users()
        target_index = next(
            (index for index, user in enumerate(users) if user.get("email", "").lower() == submitted_email),
            None,
        )
        if target_index is None:
            flash("Email tidak ditemukan.", "danger")
            return render_template("forgot_password.html", submitted_email=submitted_email, reset_link=None)

        token = secrets.token_urlsafe(32)
        users[target_index]["reset_token"] = token
        users[target_index]["reset_expires_at"] = (
            datetime.utcnow() + timedelta(minutes=app.config["RESET_LINK_MINUTES"])
        ).isoformat()
        save_users(users)
        reset_link = urljoin(request.host_url, url_for("reset_password", token=token).lstrip("/"))
        app.logger.info("Tautan atur ulang kata sandi: %s", reset_link)
        print(f"Tautan atur ulang kata sandi: {reset_link}")
        flash("Tautan atur ulang berhasil dibuat dan berlaku selama 15 menit.", "success")

    return render_template("forgot_password.html", submitted_email=submitted_email, reset_link=reset_link)


@app.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token: str) -> Any:
    users, index, user = find_user_by_reset_token(token)
    if user is None or index is None:
        flash("Tautan atur ulang tidak valid.", "danger")
        return redirect(url_for("forgot_password"))

    try:
        expires_at = datetime.fromisoformat(user.get("reset_expires_at", ""))
    except (TypeError, ValueError):
        expires_at = datetime.min

    if datetime.utcnow() > expires_at:
        users[index]["reset_token"] = None
        users[index]["reset_expires_at"] = None
        save_users(users)
        flash("Tautan atur ulang sudah kedaluwarsa.", "danger")
        return redirect(url_for("forgot_password"))

    if request.method == "POST":
        password = request.form.get("password", "")
        confirmation = request.form.get("confirm_password", "")
        errors = []
        password_error = validate_password(password)
        if password_error:
            errors.append(password_error)
        if password != confirmation:
            errors.append("Konfirmasi kata sandi harus sama dengan kata sandi.")
        if errors:
            for message in errors:
                flash(message, "danger")
            return render_template("reset_password.html", token=token)

        users[index]["password_hash"] = generate_password_hash(password)
        users[index]["reset_token"] = None
        users[index]["reset_expires_at"] = None
        save_users(users)
        flash("Kata sandi berhasil diperbarui. Silakan masuk.", "success")
        return redirect(url_for("login"))

    return render_template("reset_password.html", token=token)


@app.route("/logout")
def logout() -> Any:
    session.clear()
    flash("Anda telah keluar dari sistem.", "success")
    return redirect(url_for("login"))


@app.route("/", methods=["GET", "POST"])
@login_required
def index() -> Any:
    cleanup_old_uploads(app.config["UPLOAD_FOLDER"], app.config["UPLOAD_MAX_AGE_HOURS"])
    result: WeightedProductResult | None = None
    form_state = {
        "source_type": session.get("last_source_type", "google_sheet"),
        "google_sheet_url": session.get("last_google_sheet_url", ""),
        "sheet_name": session.get("last_sheet_name", ""),
        "sheet_gid": session.get("last_sheet_gid", ""),
        "weights": session.get("last_initial_weights", {item["code"]: "" for item in Config.CRITERIA}),
    }

    if request.method == "POST":
        try:
            weights = parse_weights(request.form)
            source_type = request.form.get("source_type", "google_sheet")
            form_state["source_type"] = source_type
            form_state["weights"] = weights

            if source_type == "google_sheet":
                google_url = request.form.get("google_sheet_url", "").strip()
                sheet_name = request.form.get("sheet_name", "").strip()
                sheet_gid = request.form.get("sheet_gid", "").strip()
                form_state.update(
                    {"google_sheet_url": google_url, "sheet_name": sheet_name, "sheet_gid": sheet_gid}
                )
                dataframe, source_name = load_google_sheet(
                    google_url,
                    gid=sheet_gid or None,
                    sheet_name=sheet_name or None,
                    timeout=app.config["REQUEST_TIMEOUT"],
                )
                result = run_weighted_product((dataframe, source_name), weights, Config)
                clear_result_session()
                session["last_source_type"] = "google_sheet"
                session["last_google_sheet_url"] = google_url
                session["last_sheet_name"] = sheet_name
                session["last_sheet_gid"] = sheet_gid

            elif source_type == "upload":
                uploaded = request.files.get("data_file")
                if uploaded is None or not uploaded.filename:
                    raise WeightedProductError("Pilih file CSV, XLSX, atau XLS terlebih dahulu.")
                if not allowed_file(uploaded.filename):
                    raise WeightedProductError("Format file harus CSV, XLSX, atau XLS.")
                original_name = secure_filename(uploaded.filename)
                saved_name = f"{uuid.uuid4().hex}_{original_name}"
                saved_path = os.path.join(app.config["UPLOAD_FOLDER"], saved_name)
                uploaded.save(saved_path)
                result = run_weighted_product(saved_path, weights, Config)
                clear_result_session()
                session["last_source_type"] = "upload"
                session["last_uploaded_file"] = saved_name
            else:
                raise WeightedProductError("Jenis sumber data tidak dikenali.")

            session["last_initial_weights"] = weights
            session["last_result_timestamp"] = datetime.now().isoformat(timespec="seconds")
            flash("Data berhasil diproses menggunakan metode Weighted Product.", "success")

        except WeightedProductError as exc:
            flash(str(exc), "danger")
        except Exception as exc:  # pragma: no cover - perlindungan terakhir aplikasi
            app.logger.exception("Kesalahan pemrosesan Weighted Product")
            flash(f"Terjadi kesalahan yang tidak terduga: {exc}", "danger")

    elif session.get("last_source_type"):
        try:
            result = build_result_from_session()
        except WeightedProductError as exc:
            flash(str(exc), "danger")
        except Exception as exc:  # pragma: no cover
            app.logger.exception("Gagal memuat hasil terakhir")
            flash(f"Hasil terakhir tidak dapat dimuat: {exc}", "danger")

    return render_template(
        "index.html",
        result=result,
        form_state=form_state,
        alternatives=Config.ALTERNATIVES,
        criteria=Config.CRITERIA,
    )


def require_result() -> WeightedProductResult:
    result = build_result_from_session()
    if result is None:
        raise WeightedProductError("Belum ada data yang diproses. Jalankan Weighted Product terlebih dahulu.")
    return result


def _create_formal_pdf(report_type: str, result: WeightedProductResult) -> BytesIO:
    """Membuat PDF formal dengan kop surat, tanggal Indonesia, dan tanda tangan."""

    logo_path = os.path.join(app.root_path, "static", "assets", "logo_unindra.png")
    return create_pdf_report(
        report_type,
        result,
        logo_path=logo_path,
        identity=app.config["REPORT_IDENTITY"],
        timezone_name=app.config["REPORT_TIMEZONE"],
    )


def send_pdf(report_type: str, filename: str) -> Response:
    result = require_result()
    buffer = _create_formal_pdf(report_type, result)
    return send_file(buffer, as_attachment=True, download_name=filename, mimetype="application/pdf")


@app.route("/laporan/ringkasan")
@login_required
def report_summary() -> Any:
    try:
        return send_pdf("ringkasan", "laporan_ringkasan_hasil_keputusan.pdf")
    except WeightedProductError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("index") + "#laporan")


@app.route("/laporan/preprocessing")
@login_required
def report_preprocessing() -> Any:
    try:
        return send_pdf("preprocessing", "laporan_preprocessing_data.pdf")
    except WeightedProductError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("index") + "#laporan")


@app.route("/laporan/perhitungan")
@login_required
def report_calculation() -> Any:
    try:
        return send_pdf("perhitungan", "laporan_perhitungan_weighted_product.pdf")
    except WeightedProductError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("index") + "#laporan")


@app.route("/laporan/visualisasi")
@login_required
def report_visualization() -> Any:
    try:
        return send_pdf("visualisasi", "laporan_visualisasi_pemeringkatan.pdf")
    except WeightedProductError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("index") + "#laporan")


@app.route("/laporan/download/<report_type>/<file_type>")
@login_required
def download_report(report_type: str, file_type: str) -> Any:
    try:
        result = require_result()
        report_type = report_type.lower()
        file_type = file_type.lower()

        if file_type == "pdf":
            mapping = {
                "ringkasan": ("ringkasan", "laporan_ringkasan_hasil_keputusan.pdf"),
                "preprocessing": ("preprocessing", "laporan_preprocessing_data.pdf"),
                "perhitungan": ("perhitungan", "laporan_perhitungan_weighted_product.pdf"),
                "visualisasi": ("visualisasi", "laporan_visualisasi_pemeringkatan.pdf"),
            }
            if report_type not in mapping:
                raise WeightedProductError("Jenis laporan PDF tidak dikenali.")
            internal_type, filename = mapping[report_type]
            return send_file(
                _create_formal_pdf(internal_type, result),
                as_attachment=True,
                download_name=filename,
                mimetype="application/pdf",
            )

        if report_type == "preprocessing":
            dataframe = result_to_preprocessing_dataframe(result)
            if file_type == "csv":
                return export_dataframe(dataframe, "laporan_preprocessing_data.csv", "csv")
            if file_type == "xlsx":
                return export_dataframe(dataframe, "laporan_preprocessing_data.xlsx", "xlsx")

        if report_type == "perhitungan":
            if file_type == "csv":
                return export_dataframe(
                    build_combined_calculation_csv(result),
                    "laporan_perhitungan_weighted_product.csv",
                    "csv",
                )
            if file_type == "xlsx":
                return export_calculation_xlsx(result)

        raise WeightedProductError("Kombinasi jenis dan format laporan tidak didukung.")
    except WeightedProductError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("index") + "#laporan")


@app.errorhandler(413)
def file_too_large(_: Exception) -> tuple[str, int] | Any:
    flash("Ukuran file melebihi batas 16 MB.", "danger")
    return redirect(url_for("index")), 413


@app.errorhandler(404)
def not_found(_: Exception) -> tuple[str, int]:
    return "Halaman tidak ditemukan.", 404


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "false").lower() == "true", host="0.0.0.0", port=int(os.getenv("PORT", "5000")))
