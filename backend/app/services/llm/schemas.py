"""Schemas for LLM-generated edit plans."""

from pydantic import BaseModel, Field


class LlmClipSelection(BaseModel):
    """Clip selection produced by an LLM edit planner."""

    clip_id: str = Field(description="Existing clip segment ID selected for the edit.")
    video_asset_id: str | None = Field(
        default=None,
        description="Raw video asset ID that owns the selected clip.",
    )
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


class LlmClipScores(BaseModel):
    """LLM-generated score set for one raw clip segment."""

    usable_score: float = Field(description="Whether the clip is usable.", ge=0, le=1)
    hook_potential_score: float = Field(description="Opening hook potential.", ge=0, le=1)
    clarity_score: float = Field(description="Expression clarity.", ge=0, le=1)
    speaker_energy_score: float = Field(description="Speaker energy.", ge=0, le=1)
    information_density_score: float = Field(description="Information density.", ge=0, le=1)
    topic_relevance_score: float = Field(description="Relevance to the batch goal.", ge=0, le=1)
    novelty_score: float = Field(description="Novelty or contrarian value.", ge=0, le=1)
    trust_score: float = Field(description="Perceived credibility.", ge=0, le=1)
    cta_potential_score: float = Field(description="Call-to-action potential.", ge=0, le=1)
    risk_score: float = Field(
        description="Risk from low quality, sensitive claims, or waste.",
        ge=0,
        le=1,
    )


class LlmClipAssessment(BaseModel):
    """LLM assessment for one raw clip segment."""

    clip_id: str = Field(description="Existing clip segment ID.")
    scores: LlmClipScores = Field(description="Clip score set.")
    recommended_usage: str = Field(
        description="opening_candidate/body_candidate/cta_candidate/discard"
    )
    topic_tags: list[str] = Field(description="Topic tags.")
    selling_points: list[str] = Field(description="Selling points found in the clip.")
    pain_points: list[str] = Field(description="Pain points found in the clip.")
    key_quotes: list[str] = Field(description="Short quotable phrases.")
    problems: list[str] = Field(description="Detected issues.")
    reason: str = Field(description="Brief scoring reason.")


class LlmClipAssessmentBatch(BaseModel):
    """Batch of LLM clip assessments."""

    clips: list[LlmClipAssessment] = Field(description="Assessed clips.")
