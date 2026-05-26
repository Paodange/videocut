"""Edit plan generation services."""

import json
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.storage import StorageManager
from app.models.clip_segment import ClipSegment
from app.models.edit_version import EditVersion, EditVersionStatus
from app.models.style_profile import StyleProfile
from app.services.llm.client import LlmError, OpenAICompatibleJsonClient
from app.services.llm.prompts import EDIT_PLAN_SYSTEM_PROMPT, build_edit_plan_prompt
from app.services.llm.schemas import LlmEditPlan, LlmEditPlanBatch


class EditPlanningError(RuntimeError):
    """Raised when candidate edit plans cannot be generated."""


class EditPlanningService:
    """Generate structured edit plans from a style profile and raw clip segments."""

    def __init__(
        self,
        db: Session,
        storage_manager: StorageManager,
        llm_client: OpenAICompatibleJsonClient | None = None,
    ) -> None:
        """Create an edit planning service.

        Args:
            db: Active SQLAlchemy database session.
            storage_manager: Storage helper used to build artifact paths.
            llm_client: Optional OpenAI-compatible JSON client.
        """
        self.db = db
        self.storage_manager = storage_manager
        self.llm_client = llm_client or OpenAICompatibleJsonClient()

    def create_candidate_plans(
        self,
        style_profile_id: str,
        raw_video_asset_ids: list[str],
        goal: str,
    ) -> list[EditVersion]:
        """Generate three candidate edit plans.

        Args:
            style_profile_id: Style profile ID to guide planning.
            raw_video_asset_ids: Raw video asset IDs whose segments should be mixed.
            goal: User-defined goal for this editing batch.

        Raises:
            EditPlanningError: Raised when the style profile or raw segments are missing.
        """
        profile = self.db.get(StyleProfile, style_profile_id)
        if profile is None:
            raise EditPlanningError("Style profile not found.")
        if not raw_video_asset_ids:
            raise EditPlanningError("At least one raw video asset ID is required.")

        clips = self._list_clips(raw_video_asset_ids)
        if not clips:
            raise EditPlanningError("No clip segments found for the selected raw video assets.")

        versions = self._create_llm_versions(profile, clips, raw_video_asset_ids, goal)
        if versions is None:
            versions = self._create_rule_versions(profile, clips, raw_video_asset_ids, goal)
        self.db.add_all(versions)
        self.db.commit()
        for version in versions:
            self.db.refresh(version)
        return versions

    def list_versions(self, style_profile_id: str | None = None) -> list[EditVersion]:
        """Return edit versions, optionally filtered by style profile.

        Args:
            style_profile_id: Optional style profile ID filter.
        """
        statement = select(EditVersion).order_by(EditVersion.created_at.desc())
        if style_profile_id is not None:
            statement = statement.where(EditVersion.style_profile_id == style_profile_id)
        return list(self.db.scalars(statement).all())

    def get_version(self, version_id: str) -> EditVersion | None:
        """Return a single edit version by ID.

        Args:
            version_id: Unique edit version ID.
        """
        return self.db.get(EditVersion, version_id)

    def _create_rule_versions(
        self,
        profile: StyleProfile,
        clips: list[ClipSegment],
        raw_video_asset_ids: list[str],
        goal: str,
    ) -> list[EditVersion]:
        """Create deterministic fallback edit versions."""
        strategies = [
            ("hook_first", "High-hook opening version"),
            ("dense_info", "Information-dense version"),
            ("steady_pace", "Steady pacing version"),
        ]
        return [
            self._create_version(profile, clips, raw_video_asset_ids, goal, strategy, label)
            for strategy, label in strategies
        ]

    def _create_llm_versions(
        self,
        profile: StyleProfile,
        clips: list[ClipSegment],
        raw_video_asset_ids: list[str],
        goal: str,
    ) -> list[EditVersion] | None:
        """Create LLM-generated edit versions when enabled.

        Returns:
            Generated edit versions, or None when LLM is disabled or fails.
        """
        if not settings.llm_enabled:
            return None
        try:
            profile_artifact = self._read_json(Path(profile.profile_json_path))
            prompt = build_edit_plan_prompt(profile, profile_artifact, clips[:12], goal)
            response = self.llm_client.generate_json(EDIT_PLAN_SYSTEM_PROMPT, prompt)
            batch = LlmEditPlanBatch.model_validate(self._extract_edit_plan_batch(response))
            return [
                self._create_version_from_llm_plan(
                    profile=profile,
                    raw_video_asset_ids=raw_video_asset_ids,
                    goal=goal,
                    plan=plan,
                    clips=clips,
                )
                for plan in batch.plans
            ]
        except (LlmError, ValueError, OSError) as exc:
            self._write_llm_fallback_log(profile.id, raw_video_asset_ids, str(exc))
            return None

    def _extract_edit_plan_batch(self, response: dict) -> dict:
        """Return the edit plan batch from common LLM JSON shapes.

        Args:
            response: Parsed JSON object returned by the LLM.
        """
        plans = response.get("plans")
        if isinstance(plans, list):
            return response
        for key in ("edit_plans", "candidate_plans", "versions"):
            nested = response.get(key)
            if isinstance(nested, list):
                return {"plans": nested}
        batch = response.get("batch")
        if isinstance(batch, dict):
            return self._extract_edit_plan_batch(batch)
        return response

    def _create_version(
        self,
        profile: StyleProfile,
        clips: list[ClipSegment],
        raw_video_asset_ids: list[str],
        goal: str,
        strategy: str,
        label: str,
    ) -> EditVersion:
        """Create one edit version and write its edit plan artifact."""
        version_id = self._build_version_id(strategy)
        selected_clips = self._select_clips(clips, strategy)
        plan_path = self.storage_manager.analysis_dir / f"{version_id}.edit_plan.json"
        plan = self._build_plan(
            version_id=version_id,
            profile=profile,
            raw_video_asset_ids=raw_video_asset_ids,
            selected_clips=selected_clips,
            goal=goal,
            strategy=strategy,
            label=label,
        )
        self._write_json(plan_path, plan)
        return EditVersion(
            id=version_id,
            style_profile_id=profile.id,
            source_clip_ids_json=json.dumps(
                [clip.id for clip in selected_clips],
                ensure_ascii=False,
            ),
            edit_plan_json_path=str(plan_path),
            status=EditVersionStatus.PLANNED,
        )

    def _create_version_from_llm_plan(
        self,
        profile: StyleProfile,
        raw_video_asset_ids: list[str],
        goal: str,
        plan: LlmEditPlan,
        clips: list[ClipSegment],
    ) -> EditVersion:
        """Create one edit version from a validated LLM edit plan."""
        clip_by_id = {clip.id: clip for clip in clips}
        selected_clip_ids = [selection.clip_id for selection in plan.clip_sequence]
        selected_video_asset_ids: set[str] = set()
        for selection in plan.clip_sequence:
            clip = clip_by_id.get(selection.clip_id)
            if clip is None:
                raise ValueError(f"LLM selected unknown clip ID: {selection.clip_id}")
            selected_video_asset_ids.add(clip.video_asset_id)
            if selection.start_time < clip.start_time or selection.end_time > clip.end_time:
                raise ValueError(f"LLM selected time range outside clip: {selection.clip_id}")
            if selection.end_time <= selection.start_time:
                raise ValueError(f"LLM selected invalid time range: {selection.clip_id}")
            if selection.video_asset_id and selection.video_asset_id != clip.video_asset_id:
                raise ValueError(f"LLM selected mismatched video asset: {selection.clip_id}")
        if len(raw_video_asset_ids) > 1 and len(selected_video_asset_ids) < 2:
            raise ValueError("LLM plan did not mix clips from multiple raw videos.")
        if len(clips) > 1 and len(set(selected_clip_ids)) < min(2, len(selected_clip_ids)):
            raise ValueError("LLM plan repeats the same clip too much.")

        version_id = self._build_version_id(f"llm-{plan.strategy}")
        plan_path = self.storage_manager.analysis_dir / f"{version_id}.edit_plan.json"
        plan_payload = {
            "version_id": version_id,
            "style_profile_id": profile.id,
            "raw_video_asset_id": raw_video_asset_ids[0],
            "raw_video_asset_ids": raw_video_asset_ids,
            "strategy": plan.strategy,
            "label": plan.label,
            "goal": goal,
            "target_duration": plan.target_duration,
            "hook_text": plan.hook_text,
            "clip_sequence": [
                {
                    **selection.model_dump(),
                    "video_asset_id": clip_by_id[selection.clip_id].video_asset_id,
                }
                for selection in plan.clip_sequence
            ],
            "subtitle_style": plan.subtitle_style,
            "bgm_style": plan.bgm_style,
            "transition_style": plan.transition_style,
            "cover_text": plan.cover_text,
            "title_suggestion": plan.title_suggestion,
            "reasoning_summary": plan.reasoning_summary,
            "generated_by": "llm",
            "created_at": datetime.now(UTC).isoformat(),
        }
        self._write_json(plan_path, plan_payload)
        return EditVersion(
            id=version_id,
            style_profile_id=profile.id,
            source_clip_ids_json=json.dumps(selected_clip_ids, ensure_ascii=False),
            edit_plan_json_path=str(plan_path),
            status=EditVersionStatus.PLANNED,
        )

    def _build_plan(
        self,
        version_id: str,
        profile: StyleProfile,
        raw_video_asset_ids: list[str],
        selected_clips: list[ClipSegment],
        goal: str,
        strategy: str,
        label: str,
    ) -> dict:
        """Build a deterministic MVP edit plan JSON payload."""
        total_duration = sum(clip.end_time - clip.start_time for clip in selected_clips)
        return {
            "version_id": version_id,
            "style_profile_id": profile.id,
            "raw_video_asset_id": raw_video_asset_ids[0],
            "raw_video_asset_ids": raw_video_asset_ids,
            "strategy": strategy,
            "label": label,
            "goal": goal,
            "target_duration": round(total_duration, 3),
            "hook_text": self._hook_text(strategy, goal),
            "clip_sequence": [
                {
                    "clip_id": clip.id,
                    "video_asset_id": clip.video_asset_id,
                    "start_time": clip.start_time,
                    "end_time": clip.end_time,
                    "recommended_usage": clip.recommended_usage,
                }
                for clip in selected_clips
            ],
            "subtitle_style": "center-bottom high-contrast captions",
            "bgm_style": "light rhythmic background music",
            "transition_style": "hard cut",
            "cover_text": self._cover_text(strategy, goal),
            "title_suggestion": self._title_suggestion(goal),
            "reasoning_summary": (
                f"Generated as a {label.lower()} using {len(selected_clips)} analyzed "
                "raw footage segments and the selected account style profile."
            ),
            "created_at": datetime.now(UTC).isoformat(),
        }

    def _select_clips(self, clips: list[ClipSegment], strategy: str) -> list[ClipSegment]:
        """Select clips for a planning strategy."""
        ordered_clips = self._interleave_by_asset(clips)
        if strategy == "hook_first":
            hook_candidates = [
                clip for clip in ordered_clips if clip.recommended_usage == "opening_candidate"
            ]
            body_candidates = [
                clip for clip in ordered_clips if clip.recommended_usage != "opening_candidate"
            ]
            return (hook_candidates + body_candidates)[:3]
        if strategy == "dense_info":
            return ordered_clips[:4]
        return ordered_clips[:3]

    def _interleave_by_asset(self, clips: list[ClipSegment]) -> list[ClipSegment]:
        """Interleave clips from different raw assets so fallback plans are true mixed edits."""
        grouped: dict[str, list[ClipSegment]] = {}
        for clip in sorted(clips, key=lambda item: (item.video_asset_id, item.start_time)):
            grouped.setdefault(clip.video_asset_id, []).append(clip)
        ordered: list[ClipSegment] = []
        while any(grouped.values()):
            for asset_id in list(grouped.keys()):
                if grouped[asset_id]:
                    ordered.append(grouped[asset_id].pop(0))
        return ordered

    def _hook_text(self, strategy: str, goal: str) -> str:
        """Return a placeholder hook text for an edit strategy."""
        if strategy == "hook_first":
            return f"先看这个关键点，再决定要不要继续做{goal}。"
        if strategy == "dense_info":
            return f"这条视频把{goal}的重点一次讲清楚。"
        return f"用一个更稳的节奏讲清楚{goal}。"

    def _cover_text(self, strategy: str, goal: str) -> str:
        """Return a placeholder cover text for an edit strategy."""
        if strategy == "hook_first":
            return f"{goal}关键点"
        if strategy == "dense_info":
            return f"{goal}重点整理"
        return f"{goal}实操思路"

    def _title_suggestion(self, goal: str) -> str:
        """Return a placeholder title suggestion for an edit batch goal."""
        return f"{goal}：这几个细节值得先看"

    def _list_clips(self, raw_video_asset_ids: list[str]) -> list[ClipSegment]:
        """Return clip segments for raw video assets ordered by source and start time."""
        statement = (
            select(ClipSegment)
            .where(ClipSegment.video_asset_id.in_(raw_video_asset_ids))
            .order_by(ClipSegment.video_asset_id.asc())
            .order_by(ClipSegment.start_time.asc())
        )
        return list(self.db.scalars(statement).all())

    def _build_version_id(self, strategy: str) -> str:
        """Build a readable edit version ID."""
        timestamp = datetime.now(UTC).strftime("%Y%m%d%H%M%S%f")
        return f"edit-{strategy}-{timestamp}"

    def _read_json(self, path: Path) -> dict:
        """Read a JSON artifact from disk."""
        return json.loads(path.read_text(encoding="utf-8"))

    def _write_json(self, path: Path, payload: dict) -> None:
        """Write an edit plan JSON artifact with UTF-8 encoding."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def _write_llm_fallback_log(
        self,
        style_profile_id: str,
        raw_video_asset_ids: list[str],
        error_message: str,
    ) -> None:
        """Write a diagnostic log when LLM planning falls back to rules."""
        log_dir = self.storage_manager.analysis_dir / "llm_runs"
        log_path = log_dir / f"edit-plan-fallback-{self._build_version_id('error')}.json"
        payload = {
            "style_profile_id": style_profile_id,
            "raw_video_asset_ids": raw_video_asset_ids,
            "error": error_message,
            "fallback": "rule_based_edit_planning",
            "created_at": datetime.now(UTC).isoformat(),
        }
        self._write_json(log_path, payload)
