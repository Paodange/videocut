"""Prompt templates for LLM-assisted planning."""

import json

from app.models.clip_segment import ClipSegment
from app.models.style_profile import StyleProfile

EDIT_PLAN_SYSTEM_PROMPT = """
You are an expert short-video editor.
Return only valid JSON. Do not include markdown.
You must generate exactly three edit plans.
Only use clip IDs provided by the user.
Every selected time range must stay within the provided clip start/end range.
""".strip()

STYLE_PROFILE_SYSTEM_PROMPT = """
You are an expert short-video strategist and editor.
Analyze historical short-video artifacts and infer the account's reusable style.
Return only valid JSON. Do not include markdown.
Focus on actionable editing rules that can guide future automated mixed edits.
The JSON must match the user's required_output_shape exactly.
Do not leave arrays or strings empty. Infer cautiously from metadata when transcripts are limited.
Every editing_rules item must be concrete enough for deterministic code or a human editor.
""".strip()

CLIP_SCORING_SYSTEM_PROMPT = """
You are an expert short-video producer.
Score raw footage segments for automated editing.
Return only valid JSON. Do not include markdown.
Only score clip IDs provided by the user.
Use recommended_usage values: opening_candidate, body_candidate, cta_candidate, discard.
""".strip()

KEYFRAME_VISION_SYSTEM_PROMPT = """
You are an expert short-video visual analyst.
Analyze sampled keyframes from a published vertical short video.
Return only valid JSON. Do not include markdown.
Focus on visual signals that help future automated editing match this account's style.
Do not identify real people. Describe visible composition, text, products, motion cues, and quality.
""".strip()


def build_edit_plan_prompt(
    profile: StyleProfile,
    profile_artifact: dict,
    clips: list[ClipSegment],
    goal: str,
) -> str:
    """Build a compact prompt for edit plan generation.

    Args:
        profile: Style profile database record.
        profile_artifact: Parsed style profile JSON artifact.
        clips: Candidate raw clip segments.
        goal: User-defined editing batch goal.
    """
    clip_payload = [
        {
            "clip_id": clip.id,
            "video_asset_id": clip.video_asset_id,
            "start_time": clip.start_time,
            "end_time": clip.end_time,
            "transcript": clip.transcript,
            "scores": json.loads(clip.scores_json),
            "tags": json.loads(clip.tags_json),
            "recommended_usage": clip.recommended_usage,
        }
        for clip in clips
    ]
    payload = {
        "goal": goal,
        "style_profile_id": profile.id,
        "style_profile": profile_artifact,
        "candidate_clips": clip_payload,
        "required_output_shape": {
            "plans": [
                {
                    "strategy": "short_snake_case",
                    "label": "human readable label",
                    "target_duration": 24.0,
                    "hook_text": "opening hook",
                    "clip_sequence": [
                        {
                            "clip_id": "existing clip id",
                            "video_asset_id": "raw video asset id for this clip",
                            "start_time": 0.0,
                            "end_time": 5.0,
                            "recommended_usage": "opening_candidate",
                        }
                    ],
                    "subtitle_style": "subtitle instruction",
                    "bgm_style": "music instruction",
                    "transition_style": "transition instruction",
                    "cover_text": "cover text",
                    "title_suggestion": "title",
                    "reasoning_summary": "brief reason",
                }
            ]
        },
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def build_style_profile_prompt(source_video_ids: list[str], analysis_artifacts: list[dict]) -> str:
    """Build a compact prompt for account style profile generation.

    Args:
        source_video_ids: Historical video asset IDs used by the profile.
        analysis_artifacts: Parsed analysis JSON artifacts.
    """
    compact_artifacts = []
    for artifact in analysis_artifacts:
        compact_artifacts.append(
            {
                "video_asset_id": artifact.get("video_asset_id"),
                "duration_seconds": artifact.get("duration_seconds"),
                "width": artifact.get("width"),
                "height": artifact.get("height"),
                "frame_rate": artifact.get("frame_rate"),
                "has_audio": artifact.get("has_audio"),
                "keyframe_count": len(artifact.get("keyframes", [])),
                "transcript_summary_input": artifact.get("transcript_text", ""),
                "transcript_quality": artifact.get("transcript_quality", {}),
                "opening_transcript": artifact.get("opening_transcript", ""),
                "ending_transcript": artifact.get("ending_transcript", ""),
                "scene_detection": artifact.get("scene_detection_summary", {}),
                "keyframe_visual_summary": artifact.get("keyframe_visual_summary", {}),
            }
        )
    payload = {
        "source_video_ids": source_video_ids,
        "analysis_artifacts": compact_artifacts,
        "required_output_shape": {
            "opening_hook_types": ["pain point hook", "contrarian hook"],
            "pacing": "short actionable pacing description",
            "subtitle_style": {
                "position": "bottom",
                "density": "high",
                "tone": "short punchy phrases",
            },
            "visual_style_notes": ["close-up talking head", "hard cuts"],
            "cta_patterns": ["comment prompt"],
            "content_structure": ["hook", "problem", "solution", "cta"],
            "editing_rules": ["first 3 seconds must state a specific conflict"],
            "title_style": "short direct promise",
            "confidence": 0.7,
        },
        "minimum_quality_bar": {
            "opening_hook_types": "at least 2 non-empty items",
            "visual_style_notes": "at least 2 non-empty items",
            "content_structure": "at least 3 ordered stages",
            "editing_rules": "at least 5 concrete rules",
            "pacing": "one non-empty sentence",
            "title_style": "one non-empty phrase",
        },
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def build_keyframe_vision_prompt(video_asset_id: str, keyframe_count: int) -> str:
    """Build a compact prompt for keyframe visual analysis.

    Args:
        video_asset_id: Historical video asset ID.
        keyframe_count: Number of sampled keyframes sent to the model.
    """
    payload = {
        "video_asset_id": video_asset_id,
        "keyframe_count": keyframe_count,
        "required_output_shape": {
            "dominant_layout": "close-up talking head / product demo / mixed",
            "subject_framing": "where the person or product sits in frame",
            "subtitle_observations": {
                "present": True,
                "position": "bottom",
                "density": "high",
                "style_notes": ["large bold text", "outlined text"],
            },
            "product_or_scene_notes": ["visible product", "indoor background"],
            "visual_pacing_cues": ["frequent scene changes", "stable talking head"],
            "brand_style_signals": ["clean background", "high contrast subtitles"],
            "quality_issues": ["motion blur", "low light"],
            "editing_recommendations": [
                "keep subject centered",
                "use hard cuts between talking points",
            ],
            "confidence": 0.7,
        },
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def build_clip_scoring_prompt(clips: list[dict], goal: str) -> str:
    """Build a compact prompt for raw clip scoring.

    Args:
        clips: Candidate clip dictionaries.
        goal: User-defined editing goal.
    """
    payload = {
        "goal": goal,
        "candidate_clips": clips,
        "required_output_shape": {
            "clips": [
                {
                    "clip_id": "existing clip id",
                    "scores": {
                        "usable_score": 0.8,
                        "hook_potential_score": 0.7,
                        "clarity_score": 0.8,
                        "speaker_energy_score": 0.7,
                        "information_density_score": 0.8,
                        "topic_relevance_score": 0.8,
                        "novelty_score": 0.5,
                        "trust_score": 0.8,
                        "cta_potential_score": 0.4,
                        "risk_score": 0.1,
                    },
                    "recommended_usage": "opening_candidate",
                    "topic_tags": ["topic"],
                    "selling_points": ["selling point"],
                    "pain_points": ["pain point"],
                    "key_quotes": ["short quote"],
                    "problems": [],
                    "reason": "brief reason",
                }
            ]
        },
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)
