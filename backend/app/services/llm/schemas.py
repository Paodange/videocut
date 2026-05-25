"""Schemas for LLM-generated edit plans."""

from pydantic import BaseModel, Field


class LlmClipSelection(BaseModel):
    """Clip selection produced by an LLM edit planner."""

    clip_id: str = Field(description="Existing clip segment ID selected for the edit.")
    start_time: float = Field(description="Clip start time in seconds.")
    end_time: float = Field(description="Clip end time in seconds.")
    recommended_usage: str = Field(description="Recommended role for this clip.")


class LlmEditPlan(BaseModel):
    """Single edit plan produced by an LLM."""

    strategy: str = Field(description="Short machine-readable strategy name.")
    label: str = Field(description="Human-readable strategy label.")
    target_duration: float = Field(description="Target duration in seconds.")
    hook_text: str = Field(description="Opening hook text.")
    clip_sequence: list[LlmClipSelection] = Field(description="Ordered selected clips.")
    subtitle_style: str = Field(description="Subtitle style instruction.")
    bgm_style: str = Field(description="Background music style instruction.")
    transition_style: str = Field(description="Transition style instruction.")
    cover_text: str = Field(description="Cover text suggestion.")
    title_suggestion: str = Field(description="Title suggestion.")
    reasoning_summary: str = Field(description="Reasoning summary for this plan.")


class LlmEditPlanBatch(BaseModel):
    """Batch of three LLM-generated edit plans."""

    plans: list[LlmEditPlan] = Field(
        description="Candidate edit plans.",
        min_length=3,
        max_length=3,
    )


class LlmSubtitleStyle(BaseModel):
    """Subtitle style inferred from historical videos."""

    position: str = Field(description="Common subtitle position.")
    density: str = Field(description="Subtitle density.")
    tone: str = Field(description="Subtitle language tone.")


class LlmStyleProfile(BaseModel):
    """LLM-generated account style profile."""

    opening_hook_types: list[str] = Field(description="Common opening hook patterns.")
    pacing: str = Field(description="Observed pacing and rhythm.")
    subtitle_style: LlmSubtitleStyle = Field(description="Observed subtitle style.")
    visual_style_notes: list[str] = Field(description="Visual style observations.")
    cta_patterns: list[str] = Field(description="Call-to-action patterns.")
    content_structure: list[str] = Field(description="Common narrative structure.")
    editing_rules: list[str] = Field(description="Actionable editing rules for future videos.")
    title_style: str = Field(description="Suggested title style based on historical videos.")
    confidence: float = Field(description="Confidence score from 0 to 1.", ge=0, le=1)
