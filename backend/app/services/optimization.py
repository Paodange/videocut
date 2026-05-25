"""Optimization report generation services."""

import json
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.storage import StorageManager
from app.models.edit_version import EditVersion
from app.models.optimization_report import OptimizationReport
from app.models.performance_record import PerformanceRecord
from app.models.style_profile import StyleProfile


class OptimizationError(RuntimeError):
    """Raised when an optimization report cannot be generated."""


class OptimizationReportService:
    """Generate data-backed recommendations from imported performance metrics."""

    def __init__(self, db: Session, storage_manager: StorageManager) -> None:
        """Create an optimization report service.

        Args:
            db: Active SQLAlchemy database session.
            storage_manager: Storage helper used to build report artifact paths.
        """
        self.db = db
        self.storage_manager = storage_manager

    def create_report(self, style_profile_id: str) -> OptimizationReport:
        """Generate an optimization report for a style profile.

        Args:
            style_profile_id: Style profile ID to optimize.

        Raises:
            OptimizationError: Raised when there is no profile or no performance data.
        """
        profile = self.db.get(StyleProfile, style_profile_id)
        if profile is None:
            raise OptimizationError("Style profile not found.")

        versions = self._versions_for_profile(style_profile_id)
        version_ids = [version.id for version in versions]
        records = self._records_for_versions(version_ids)
        if not records:
            raise OptimizationError("No performance records found for this style profile.")

        report_id = self._build_report_id()
        report_path = self.storage_manager.analysis_dir / f"{report_id}.optimization_report.json"
        recommendations = self._build_recommendations(style_profile_id, versions, records)
        self._write_json(report_path, recommendations)

        report = OptimizationReport(
            id=report_id,
            style_profile_id=style_profile_id,
            performance_record_ids_json=json.dumps(
                [record.id for record in records],
                ensure_ascii=False,
            ),
            recommendations_json_path=str(report_path),
        )
        self.db.add(report)
        self.db.commit()
        self.db.refresh(report)
        return report

    def list_reports(self, style_profile_id: str | None = None) -> list[OptimizationReport]:
        """Return optimization reports, optionally filtered by style profile.

        Args:
            style_profile_id: Optional style profile ID filter.
        """
        statement = select(OptimizationReport).order_by(OptimizationReport.created_at.desc())
        if style_profile_id is not None:
            statement = statement.where(OptimizationReport.style_profile_id == style_profile_id)
        return list(self.db.scalars(statement).all())

    def get_report(self, report_id: str) -> OptimizationReport | None:
        """Return a single optimization report by ID.

        Args:
            report_id: Unique optimization report ID.
        """
        return self.db.get(OptimizationReport, report_id)

    def _build_recommendations(
        self,
        style_profile_id: str,
        versions: list[EditVersion],
        records: list[PerformanceRecord],
    ) -> dict:
        """Build a deterministic optimization report JSON payload."""
        version_by_id = {version.id: version for version in versions}
        rows = [
            self._metrics_for_record(record, version_by_id[record.edit_version_id])
            for record in records
            if record.edit_version_id in version_by_id
        ]
        best_by_completion = max(rows, key=lambda row: row["completion_rate"])
        best_by_share_rate = max(rows, key=lambda row: row["share_rate"])
        averages = self._averages(rows)
        return {
            "style_profile_id": style_profile_id,
            "record_count": len(rows),
            "averages": averages,
            "best_by_completion_rate": best_by_completion,
            "best_by_share_rate": best_by_share_rate,
            "recommendations": {
                "continue_using": [
                    (
                        "Repeat the strategy from the highest-completion version: "
                        f"{best_by_completion['strategy']}."
                    )
                ],
                "reduce_using": self._reduce_using(rows, averages),
                "next_tests": [
                    (
                        "Generate at least one new variant using the top completion strategy "
                        "with a different hook text."
                    ),
                    (
                        "Generate one shorter variant and compare completion rate against "
                        "the current average."
                    ),
                ],
            },
            "created_at": datetime.now(UTC).isoformat(),
        }

    def _metrics_for_record(self, record: PerformanceRecord, version: EditVersion) -> dict:
        """Return calculated metrics for one performance record."""
        edit_plan = self._read_json(Path(version.edit_plan_json_path))
        views = max(record.views, 1)
        return {
            "performance_record_id": record.id,
            "edit_version_id": version.id,
            "strategy": edit_plan.get("strategy"),
            "target_duration": edit_plan.get("target_duration"),
            "views": record.views,
            "like_rate": record.likes / views,
            "comment_rate": record.comments / views,
            "share_rate": record.shares / views,
            "avg_watch_duration": record.avg_watch_duration,
            "completion_rate": record.completion_rate,
        }

    def _averages(self, rows: list[dict]) -> dict[str, float]:
        """Calculate average performance metrics across rows."""
        return {
            "like_rate": self._average([row["like_rate"] for row in rows]),
            "comment_rate": self._average([row["comment_rate"] for row in rows]),
            "share_rate": self._average([row["share_rate"] for row in rows]),
            "avg_watch_duration": self._average([row["avg_watch_duration"] for row in rows]),
            "completion_rate": self._average([row["completion_rate"] for row in rows]),
        }

    def _reduce_using(self, rows: list[dict], averages: dict[str, float]) -> list[str]:
        """Build recommendations for strategies below average completion."""
        weak_rows = [
            row for row in rows if row["completion_rate"] < averages["completion_rate"]
        ]
        if not weak_rows:
            return ["No strategy is clearly below average yet; collect more samples."]
        strategies = sorted({str(row["strategy"]) for row in weak_rows})
        return [f"Reduce or revise strategies below average completion: {', '.join(strategies)}."]

    def _versions_for_profile(self, style_profile_id: str) -> list[EditVersion]:
        """Return edit versions associated with a style profile."""
        statement = select(EditVersion).where(EditVersion.style_profile_id == style_profile_id)
        return list(self.db.scalars(statement).all())

    def _records_for_versions(self, version_ids: list[str]) -> list[PerformanceRecord]:
        """Return performance records associated with edit version IDs."""
        if not version_ids:
            return []
        statement = select(PerformanceRecord).where(
            PerformanceRecord.edit_version_id.in_(version_ids)
        )
        return list(self.db.scalars(statement).all())

    def _average(self, values: list[float]) -> float:
        """Return average for a non-empty float list."""
        return sum(values) / len(values)

    def _build_report_id(self) -> str:
        """Build a readable report ID for generated artifacts."""
        timestamp = datetime.now(UTC).strftime("%Y%m%d%H%M%S")
        return f"optimization-report-{timestamp}"

    def _read_json(self, path: Path) -> dict:
        """Read a JSON artifact from disk."""
        return json.loads(path.read_text(encoding="utf-8"))

    def _write_json(self, path: Path, payload: dict) -> None:
        """Write a JSON artifact with UTF-8 encoding."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

