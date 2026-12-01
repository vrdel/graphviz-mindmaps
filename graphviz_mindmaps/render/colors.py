"""Shade Graphviz named colors without confusing their numeric suffixes."""

from functools import lru_cache
import json
import re
import subprocess


@lru_cache(maxsize=256)
def _graphviz_rgb(name):
    # Ask the installed renderer rather than using CSS/X11 approximations.
    # The caller restricts names to letters and digits before interpolating.
    try:
        result = subprocess.run(
            ['dot', '-Tjson'], input='digraph { n [label="", color="%s"]; }' % name,
            text=True, capture_output=True, timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError('cannot resolve Graphviz color %r: %s' % (name, exc)) from exc
    if result.returncode or 'not a known color' in result.stderr:
        raise ValueError('unknown Graphviz color for shading: %s' % name)
    try:
        color = next(op['color'] for op in json.loads(result.stdout)['objects'][0]['_draw_']
                     if op['op'] == 'c')
        if not re.fullmatch(r'#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?', color):
            raise ValueError('expected an RGB color')
    except (KeyError, IndexError, StopIteration, ValueError, TypeError) as exc:
        raise ValueError('cannot read Graphviz RGB value for %r' % name) from exc
    return color


def ResolveGraphvizColorShade(value):
    """Nname adds N; N-name subtracts N from each RGB channel."""
    if not value:
        return value
    match = re.fullmatch(r'([0-9]+)(-?)([a-zA-Z][a-zA-Z0-9]*)', value)
    if not match:
        return value
    rgb = _graphviz_rgb(match[3].lower())
    delta = int(match[1]) * (-1 if match[2] else 1)
    channels = [min(255, max(0, int(rgb[i:i + 2], 16) + delta)) for i in (1, 3, 5)]
    return '#' + ''.join('%02x' % channel for channel in channels) + rgb[7:]
