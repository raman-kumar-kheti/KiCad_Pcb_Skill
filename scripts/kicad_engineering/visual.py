from __future__ import annotations
import json
from pathlib import Path
from .state import stamp, scratch_file
from .errors import EngineeringError


def record_review(
    screenshot: Path,
    observations: str,
    passed: bool,
    structured_evidence: list[str],
    project_root: Path | None = None,
) -> dict:
    if not screenshot.exists() or not observations.strip():
        raise EngineeringError('Screenshot and actual agent observations are required')
    result = {
        'screenshot': str(screenshot),
        'reviewed_at': stamp(),
        'agent_observations': observations,
        'visual_passed': passed,
        'structured_evidence': structured_evidence,
        'scope': 'Agent-authored review, not automated electrical certification',
    }
    meta_path = (
        scratch_file(project_root, 'reviews', screenshot.stem + '.review.json')
        if project_root is not None
        else screenshot.with_suffix('.review.json')
    )
    meta_path.write_text(json.dumps(result, indent=2))
    result['review_file'] = str(meta_path)
    return result
