"""Render Mermaid fences with Pele and rasterize their SVG for Graphviz."""
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import shlex
import subprocess
from xml.etree import ElementTree

from PIL import Image

from graphviz_mindmaps.render.diagram_colors import (
    DiagramColorTokens, ResolveDiagramColor,
)


def _static_svg(svg, colors=None, color_tokens=None):
    """Materialize Pele's CSS variables for SVG rasterizers without var()."""
    variable = re.compile(r'var\(\s*(--[\w-]+)\s*(?:,\s*([^()]*))?\)')
    color_tokens = DiagramColorTokens(regular_nodes=True) if color_tokens is None else color_tokens
    color_properties = {'fill', 'stroke', 'color', 'stop-color', 'flood-color', 'lighting-color'}

    def resolve_color(key, value):
        if key.strip().lower() not in color_properties:
            return value
        return ResolveDiagramColor(value, color_tokens)

    def expand(value, variables, seen=()):
        def substitute(match):
            name, fallback = match.groups()
            if name in seen:
                raise ValueError(f'cyclic Pele SVG variable: {name}')
            replacement = variables.get(name, fallback)
            if replacement is None:
                raise ValueError(f'undefined Pele SVG variable: {name}')
            return expand(replacement, variables, seen + (name,))
        while variable.search(value):
            value = variable.sub(substitute, value)
        return value

    def visit(element, inherited):
        declarations = [part.split(':', 1) for part in element.get('style', '').split(';')
                        if ':' in part]
        variables = dict(inherited)
        variables.update((key.strip(), value.strip()) for key, value in declarations
                         if key.strip().startswith('--'))
        if declarations:
            element.set('style', ';'.join(key + ':' + resolve_color(key, expand(value, variables))
                                         for key, value in declarations
                                         if not key.strip().startswith('--')))
        for key, value in list(element.attrib.items()):
            if key != 'style':
                element.set(key, resolve_color(key, expand(value, variables)))
        for child in element:
            visit(child, variables)

    try:
        root = ElementTree.fromstring(svg)
    except ElementTree.ParseError as exc:
        raise ValueError(f'Pele returned invalid SVG: {exc}') from exc
    visit(root, colors or {})
    return ElementTree.tostring(root, encoding='unicode')


def ParseMermaidFontSize(value):
    if value is None:
        return None
    try:
        size = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError('mermaid_font_size must be a positive finite number') from None
    if not math.isfinite(size) or size <= 0:
        raise ValueError('mermaid_font_size must be a positive finite number')
    return size


def ResolveMermaidBorder(value=None, foreground='#000000'):
    if value == 'theme':
        return None
    if value is None or value == 'foreground':
        return foreground
    value = str(value)
    resolved = ResolveDiagramColor(value, DiagramColorTokens(regular_nodes=True))
    if ((re.fullmatch(r'c[a-z]+(?:-?\d+)?', value) and resolved != value)
            or re.fullmatch(r'#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?', value)):
        return resolved
    raise ValueError('mermaid_border must be theme, foreground, a palette color, or #RRGGBB[AA]')


def ParseMermaidSketch(value=None, roughness=None):
    from graphviz_mindmaps.render.svgbob_sketch import ParseSvgbobSketch
    try:
        return ParseSvgbobSketch(value, roughness)
    except ValueError as exc:
        raise ValueError(str(exc).replace('svgbob_', 'mermaid_')) from None


def ParseMermaidFont(value=None):
    if value is None:
        return True
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.lower() in {'on', 'off'}:
        return value.lower() == 'on'
    raise ValueError('mermaid_font must be on or off')


def ParseMermaidFenceOptions(info, defaults, face, foreground, colors=None):
    """Build renderer arguments from node defaults and fence-local overrides."""
    options = dict(defaults)
    keys = {'mermaid_font', 'mermaid_font_size', 'mermaid_border',
            'mermaid_sketch', 'mermaid_roughness'}
    try:
        tokens = shlex.split(info)
    except ValueError as exc:
        raise ValueError(f'invalid Mermaid fence options: {exc}') from exc
    for token in tokens:
        key, separator, value = token.partition('=')
        if key not in keys or not separator or not value:
            raise ValueError(f'invalid Mermaid fence option {token!r}; expected a supported mermaid_ attribute=value')
        options[key.removeprefix('mermaid_')] = value
    inherit_font = ParseMermaidFont(options.get('font'))
    size = ParseMermaidFontSize(options.get('font_size'))
    sketch, roughness = ParseMermaidSketch(options.get('sketch'), options.get('roughness'))
    border = ResolveMermaidBorder(options.get('border'), foreground)
    # Always start with the unmodified theme so a fence can restore theme borders.
    if border is not None:
        colors = dict(colors or {}, **{'--pele-border': border})
    result = {'size': size, 'colors': colors}
    if inherit_font:
        result['face'] = face
    if sketch:
        result.update(sketch=True, roughness=roughness)
    return result


def RenderMermaidImage(source, tmpdir, width=420, colors=None, face=None, size=None, sketch=None, roughness=None):
    """Use width=None for a natural-size diagram without a layout width limit."""
    size = ParseMermaidFontSize(size)
    sketch, roughness = ParseMermaidSketch(sketch, roughness)
    from graphviz_mindmaps.render.mermaid_sketch import ApplyMermaidSketch
    from graphviz_mindmaps.render.svgbob_sketch import SketchProfile
    node = shutil.which('node')
    rasterizer = shutil.which('rsvg-convert')
    if not node:
        raise ValueError('Pele rendering requires Node.js 20 or newer on PATH')
    if not rasterizer:
        raise ValueError('Pele rendering requires rsvg-convert on PATH (librsvg2-bin)')
    profile = SketchProfile() if sketch else None
    if profile is not None:
        profile['mermaid_helper'] = hashlib.sha256(
            Path(__file__).with_name('mermaid_sketch.py').read_bytes()).hexdigest()
    color_tokens = DiagramColorTokens(regular_nodes=True)
    payload = json.dumps({'source': source, 'width': width, 'colors': colors or {},
                          'color_tokens': color_tokens,
                          'sketch': sketch, 'roughness': roughness if sketch else None,
                          'sketch_profile': profile,
                          'face': face, 'size': float(size) if size is not None else None},
                         ensure_ascii=False, sort_keys=True)
    key = hashlib.sha256(payload.encode()).hexdigest()[:20]
    directory = Path(tmpdir) / 'mermaid'
    directory.mkdir(parents=True, exist_ok=True)
    output = directory / (key + '.png')
    if output.exists():
        return output
    svgfile = directory / (key + '.svg')
    pending = directory / (key + '.rendering.png')
    try:
        result = subprocess.run([node, str(Path(__file__).with_name('pele.mjs'))],
                                input=payload, capture_output=True, text=True, timeout=30)
        if result.returncode:
            raise ValueError('Pele rendering failed: ' + (result.stderr.strip() or
                             f'node exited {result.returncode}'))
        svg = _static_svg(result.stdout, colors, color_tokens)
        if sketch:
            root = ElementTree.fromstring(svg)
            ApplyMermaidSketch(root, roughness)
            svg = ElementTree.tostring(root, encoding='unicode')
        svgfile.write_text(svg, encoding='utf-8')
        result = subprocess.run([rasterizer, '-o', str(pending), str(svgfile)],
                                capture_output=True, text=True, timeout=30)
        if result.returncode:
            raise ValueError('Pele SVG conversion failed: ' + (result.stderr.strip() or
                             f'rsvg-convert exited {result.returncode}'))
        with Image.open(pending) as image:
            image.verify()
        pending.replace(output)
    except subprocess.TimeoutExpired as exc:
        raise ValueError('Pele rendering or SVG conversion timed out after 30 seconds') from exc
    except OSError as exc:
        raise ValueError(f'cannot render Mermaid diagram: {exc}') from exc
    finally:
        pending.unlink(missing_ok=True)
    return output
