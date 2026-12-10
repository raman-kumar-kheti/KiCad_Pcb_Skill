from __future__ import annotations
import json
from pathlib import Path
from .gui import X11
from .runtime import run
from .state import stamp, scratch_file
from .errors import EngineeringError


def capture(
    output: Path,
    window: str | None = None,
    project: str = '',
    editor: str = '',
    operation_id: str = '',
    description: str = '',
    region: list[int] | None = None,
    project_root: Path | None = None,
) -> dict:
    if output.exists():
        raise EngineeringError('Screenshot output exists; use a new path')
    gui = X11()
    info = gui.inspect(window) if window else gui.active()
    output.parent.mkdir(parents=True, exist_ok=True)
    run(['import', '-window', info['id'], str(output)], timeout=20)
    from PIL import Image
    with Image.open(output) as im:
        dimensions = list(im.size)
        if region:
            x, y, w, h = region
            if min(x, y) < 0 or min(w, h) <= 0 or x + w > im.width or y + h > im.height:
                raise EngineeringError('Crop outside window')
            im.crop((x, y, x + w, y + h)).save(output)
    metadata = {
        'timestamp': stamp(),
        'project': project,
        'editor': editor,
        'window': info,
        'window_dimensions': dimensions,
        'region': region,
        'operation_id': operation_id,
        'description': description,
        'backend': 'X11 ImageMagick window capture',
        'path': str(output.resolve()),
        'agent_visually_inspected': False,
    }
    if project_root is not None:
        meta_path = scratch_file(project_root, 'screenshots', output.name + '.json')
        meta_path.write_text(json.dumps(metadata, indent=2))
        metadata['metadata_path'] = str(meta_path)
    return metadata
