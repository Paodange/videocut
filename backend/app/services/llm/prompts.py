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
""".strip()

CLIP_SCORING_SYSTEM_PROMPT = """
You are an expert short-video producer.
Score raw footage segments for automated editing.
Return only valid JSON. Do not include markdown.
Only score clip IDs provided by the user.
Use recommended_usage values: opening_candidate, body_candidate, cta_candidate, discard.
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
                "scene_detection": artifact.get("scene_detection_summary", {}),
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
