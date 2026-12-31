"""Self-contained S04 static-mesh inlining helper for FusionBench-v7."""
from pathlib import Path
import copy
import hashlib
import json

ROOT = Path(__file__).resolve().parent
ASSET = 'assets/tear_circ_199.json'


def inline_question(q, root=None):
    """Return a fresh self-contained model question with verified S04 static_mesh."""
    out = copy.deepcopy(q)
    p = out['payload']
    if p['task'] == 'S04' and 'static_mesh' not in p:
        ref = p.pop('attachment')
        if ref['path'] != ASSET:
            raise ValueError('unrecognized shared attachment: ' + str(ref['path']))
        data = ((ROOT if root is None else Path(root)) / ASSET).read_bytes()
        if hashlib.sha256(data).hexdigest() != ref['sha256']:
            raise ValueError('attachment SHA256 mismatch')
        p['static_mesh'] = json.loads(data)
    return out
