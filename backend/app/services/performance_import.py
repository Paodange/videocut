"""Performance data import services."""

import csv
import json
from io import BytesIO, StringIO
from pathlib import Path

from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.edit_version import EditVersion
from app.models.performance_record import PerformanceRecord


class PerformanceImportError(RuntimeError):
    """Raised when performance data cannot be imported."""


class PerformanceImportService:
    """Import Douyin performance data from CSV or Excel files."""

    required_fields = {
        "video_id",
        "version_id",
        "publish_time",
        "views",
        "likes",
        "comments",
        "shares",
        "avg_watch_duration",
        "completion_rate",
    }

    def __init__(self, db: Session) -> None:
        """Create a performance import service.

        Args:
            db: Active SQLAlchemy database session.
        """
        self.db = db

    def import_file(self, filename: str, content: bytes) -> list[PerformanceRecord]:
        """Import platform performance data from a CSV or Excel file.

        Args:
            filename: Uploaded file name used to infer file type.
            content: Uploaded file bytes.

        Raises:
            PerformanceImportError: Raised when format, fields, or rows are invalid.
        """
        rows = self._parse_rows(filename, content)
        if not rows:
            raise PerformanceImportError("Performance data file is empty.")
        self._validate_fields(rows[0])

        records = [self._record_from_row(row) for row in rows]
        self.db.add_all(records)
        self.db.commit()
        for record in records:
            self.db.refresh(record)
        return records

    def list_records(self, edit_version_id: str | None = None) -> list[PerformanceRecord]:
        """Return imported performance records, optionally filtered by edit version.

        Args:
            edit_version_id: Optional edit version ID filter.
        """
        statement = select(PerformanceRecord).order_by(PerformanceRecord.created_at.desc())
        if edit_version_id is not None:
            statement = statement.where(PerformanceRecord.edit_version_id == edit_version_id)
        return list(self.db.scalars(statement).all())

    def _parse_rows(self, filename: str, content: bytes) -> list[dict[str, str]]:
        """Parse supported upload formats into row dictionaries."""
        suffix = Path(filename).suffix.lower()
        if suffix == ".csv":
            return self._parse_csv(content)
        if suffix in {".xlsx", ".xlsm"}:
            return self._parse_excel(content)
        raise PerformanceImportError("Only CSV and XLSX performance files are supported.")

    def _parse_csv(self, content: bytes) -> list[dict[str, str]]:
        """Parse CSV bytes into row dictionaries."""
        text = content.decode("utf-8-sig")
        reader = csv.DictReader(StringIO(text))
        return [dict(row) for row in reader]

    def _parse_excel(self, content: bytes) -> list[dict[str, str]]:
        """Parse XLSX bytes into row dictionaries."""
        workbook = load_workbook(BytesIO(content), read_only=True, data_only=True)
        sheet = workbook.active
        rows = list(sheet.iter_rows(values_only=True))
        if not rows:
            return []
        headers = [str(value).strip() if value is not None else "" for value in rows[0]]
        parsed_rows: list[dict[str, str]] = []
        for row in rows[1:]:
            parsed_rows.append(
                {
                    header: "" if value is None else str(value)
                    for header, value in zip(headers, row, strict=False)
                }
            )
        return parsed_rows

    def _validate_fields(self, row: dict[str, str]) -> None:
        """Validate that a row contains all required import fields."""
        missing_fields = self.required_fields - set(row)
        if missing_fields:
            missing = ", ".join(sorted(missing_fields))
            raise PerformanceImportError(f"Missing required fields: {missing}")

    def _record_from_row(self, row: dict[str, str]) -> PerformanceRecord:
        """Convert a normalized data row into a performance record."""
        edit_version_id = row["version_id"].strip()
        if self.db.get(EditVersion, edit_version_id) is None:
            raise PerformanceImportError(f"Edit version not found: {edit_version_id}")
        return PerformanceRecord(
            edit_version_id=edit_version_id,
            platform="douyin",
            platform_video_id=row["video_id"].strip(),
            publish_time=row["publish_time"].strip(),
            views=self._int(row["views"], "views"),
            likes=self._int(row["likes"], "likes"),
            comments=self._int(row["comments"], "comments"),
            shares=self._int(row["shares"], "shares"),
            avg_watch_duration=self._float(row["avg_watch_duration"], "avg_watch_duration"),
            completion_rate=self._float(row["completion_rate"], "completion_rate"),
            raw_data_json=json.dumps(row, ensure_ascii=False),
        )

    def _int(self, value: str, field_name: str) -> int:
        """Parse an integer import field."""
        try:
            return int(float(value))
        except ValueError as exc:
            raise PerformanceImportError(f"Invalid integer for {field_name}: {value}") from exc

    def _float(self, value: str, field_name: str) -> float:
        """Parse a floating-point import field."""
        try:
            return float(value)
        except ValueError as exc:
            raise PerformanceImportError(f"Invalid number for {field_name}: {value}") from exc

