"""Render structured Markdown into Graphviz's restricted label grammar."""
from dataclasses import replace
from functools import lru_cache
from html import escape
import hashlib
import math
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
from urllib.parse import unquote, urlparse

from PIL import Image, ImageFont

from graphviz_mindmaps.constants import font, fontcolor
from graphviz_mindmaps.parser.attributes import RenderTransformedImage
from graphviz_mindmaps.render.image_transform import ParseImageTransformSpec
from graphviz_mindmaps.parser.markdown import Block, ParseMarkdown, ParseMarkdownTitleColors
from graphviz_mindmaps.render.code_image import ExtractCodeHighlights, RenderCodeImage
from graphviz_mindmaps.render.math import MATH_PIXELS_PER_POINT, RenderMathImage
from graphviz_mindmaps.render.mermaid import (
    ParseMermaidFenceOptions, ParseMermaidFont, ParseMermaidFontSize,
    ParseMermaidSketch, RenderMermaidImage, ResolveMermaidBorder,
)
from graphviz_mindmaps.render.svgbob_sketch import ParseSvgbobSketch
from graphviz_mindmaps.render.svgbob import ParseSvgbobBackground, ParseSvgbobFenceOptions, ParseSvgbobFill, ParseSvgbobFontSize, ParseSvgbobStrokeWidth, RenderSvgbobImage


@lru_cache(maxsize=128)
def _font(face, size, bold, italic):
    # Ask fontconfig for the same family/style Graphviz will resolve.
    pattern = face + (':weight=bold' if bold else '') + (':slant=italic' if italic else '')
    try:
        path = subprocess.run(['fc-match', '-f', '%{file}', pattern],
                              capture_output=True, text=True, check=True).stdout
        return ImageFont.truetype(path, size * 4)
    except (OSError, subprocess.CalledProcessError):
        return ImageFont.truetype('DejaVuSans.ttf', size * 4)


def _measure(text, face, size, bold=False, italic=False):
    metric = _font(face, max(1, round(size)), bold, italic)
    return metric.getlength(text) / 4


@lru_cache(maxsize=128)
def _natural_table(label, face, size, foreground, slack=1):
    """Fix a table to its intrinsic size so Graphviz cannot stretch its cells."""
    font_label = ('<FONT FACE="%s" POINT-SIZE="%g" COLOR="%s">%s</FONT>' %
                  (escape(face, quote=True), size, escape(foreground, quote=True), label))
    source = 'digraph { node [shape=plain]; list [label=<' + font_label + '>]; }'
    try:
        result = subprocess.run(['dot', '-Tplain'], input=source, capture_output=True,
                                text=True, check=True, timeout=30)
        node = next(line.split() for line in result.stdout.splitlines()
                    if line.startswith('node list '))
        # Plain output rounds inches; remove its tiny conversion noise when
        # fixing an image table, which needs no extra text-layout safety margin.
        width, height = ((math.ceil(float(value) * 72) + slack if slack else
                          math.ceil(round(float(value) * 72, 2))) for value in node[4:6])
    except (OSError, subprocess.SubprocessError, StopIteration, ValueError) as exc:
        raise ValueError('cannot determine Markdown table dimensions with Graphviz') from exc
    return label.replace('<TABLE ', f'<TABLE FIXEDSIZE="TRUE" WIDTH="{width}" HEIGHT="{height}" ', 1)


def AppendMarkdownLabel(label, body_label):
    """Append a nested table after legacy title formatting has finished."""
    head, closing = label.rsplit('</TABLE>', 1)
    return head + '<TR><TD ALIGN="LEFT" CELLPADDING="2">' + body_label + '</TD></TR></TABLE>' + closing


def RenderMarkdown(body, tmpdirs, width=420, face=None, foreground=None, size=18, code_theme='default', list_spacing=None, list_indent=None, line_spacing=None, wrap=None, diagram_colors=None, mermaid_font=None, title_colors=None, svgbob_stroke_width=None, svgbob_font_size=None, mermaid_font_size=None, svgbob_align=None, svgbob_fill=None, svgbob_sketch=None, svgbob_roughness=None, mermaid_sketch=None, mermaid_roughness=None, mermaid_border=None, svgbob_background=None, mermaid_align=None):
    # Standalone diagrams grow to their natural dimensions, independent of mdw.
    if body.diagram:
        width = 420
    if wrap is None:
        wrap = True
    elif isinstance(wrap, str) and wrap.lower() in {'on', 'off'}:
        wrap = wrap.lower() == 'on'
    elif not isinstance(wrap, bool):
        raise body.error('md_wrap must be on or off')
    mermaid_align = 'left' if mermaid_align is None else str(mermaid_align).lower()
    if mermaid_align not in {'left', 'center', 'right'}:
        raise body.error('mermaid_align must be left, center, or right')
    svgbob_align = 'left' if svgbob_align is None else str(svgbob_align).lower()
    if svgbob_align not in {'left', 'center', 'right'}:
        raise body.error('svgbob_align must be left, center, or right')
    try:
        width = float(width)
    except (TypeError, ValueError):
        raise body.error('md_width must be a positive finite number of points') from None
    if not math.isfinite(width) or width <= 0:
        raise body.error('md_width must be a positive finite number of points')
    def spacing_option(value, name):
        if value is None:
            return None
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise body.error(f'{name} must be a nonnegative finite number of points') from None
        if not math.isfinite(number) or number < 0:
            raise body.error(f'{name} must be a nonnegative finite number of points')
        return math.ceil(number)

    list_spacing = 0 if list_spacing is None else spacing_option(list_spacing, 'md_list_spacing')
    list_indent = 0 if list_indent is None else spacing_option(list_indent, 'md_list_indent')
    line_spacing = 1 if line_spacing is None else spacing_option(line_spacing, 'md_line_spacing')
    face = face or font['comic']
    foreground = foreground or fontcolor['def']
    size = max(1, float(size))
    try:
        ResolveMermaidBorder(mermaid_border, foreground)
        mermaid_font = ParseMermaidFont(mermaid_font)
        heading_colors = ParseMarkdownTitleColors(title_colors)
        svgbob_sketch, svgbob_roughness = ParseSvgbobSketch(svgbob_sketch, svgbob_roughness)
        svgbob_fill = ParseSvgbobFill(svgbob_fill)
        svgbob_background = ParseSvgbobBackground(svgbob_background)
        svgbob_stroke_width = ParseSvgbobStrokeWidth(svgbob_stroke_width)
        svgbob_font_size = size if svgbob_font_size is None else ParseSvgbobFontSize(svgbob_font_size)
        mermaid_font_size = ParseMermaidFontSize(mermaid_font_size)
        mermaid_sketch, mermaid_roughness = ParseMermaidSketch(mermaid_sketch, mermaid_roughness)
    except ValueError as exc:
        raise body.error(str(exc)) from exc
    mermaid_defaults = {
        'font': mermaid_font, 'font_size': size if mermaid_font_size is None else mermaid_font_size,
        'border': mermaid_border, 'sketch': mermaid_sketch, 'roughness': mermaid_roughness,
    }
    blocks = ([Block('fence', source=body.source, language=body.diagram)]
              if body.diagram else ParseMarkdown(body, preserve_newlines=not wrap))

    def temporary():
        if not tmpdirs:
            tmpdirs.append(tempfile.mkdtemp(prefix='gvmm-markdown-'))
        return Path(tmpdirs[-1])

    def run_html(run, text, points, bold=False, ink=None):
        value = escape(text, quote=True).replace('\t', '&#160;' * 4)
        if run.code:
            value = value.replace(' ', '&#160;')
        for enabled, tag in ((run.bold or bold, 'B'), (run.italic, 'I'), (run.strike, 'S')):
            if enabled:
                value = f'<{tag}>{value}</{tag}>'
        color = ('#174ea6' if run.link else '#202020') if run.highlight else (
            fontcolor['b'] if run.link else ink or foreground)
        family = font['mono'] if run.code else face
        return f'<FONT FACE="{escape(family, quote=True)}" POINT-SIZE="{points:g}" COLOR="{escape(color, quote=True)}">{value}</FONT>'

    def wrapped(runs, available, points, bold=False, align='LEFT', ink=None):
        # Preserve styling across adjacent runs within the same word. Split only
        # at ordinary spaces; a nonbreaking space and inline code stay intact.
        groups = []
        math_images = {}

        def math_image(run):
            key = (run.text, points, ink, run.highlight, run.link)
            if key not in math_images:
                color = ('#174ea6' if run.link else '#202020') if run.highlight else (
                    fontcolor['b'] if run.link else ink or foreground)
                try:
                    path = RenderMathImage(run.text, temporary(), size=points, color=color)
                    with Image.open(path) as equation:
                        # Explicit scaling also prevents Cairo from clipping
                        # the raster inside an intrinsic-size table cell.
                        math_images[key] = (f'<IMG SRC="{escape(str(path), quote=True)}" SCALE="TRUE"/>',
                                            equation.width / MATH_PIXELS_PER_POINT)
                except (OSError, ValueError) as exc:
                    raise body.error(str(exc), run.source_line) from exc
            return math_images[key]

        word = []
        pending_space = False
        for run in runs:
            if run.hardbreak:
                if word:
                    groups.append(('word', word))
                    word = []
                groups.append(('break', []))
                pending_space = False
                continue
            if run.image:
                raise body.error('images must occupy their own paragraph')
            pieces = [run.text] if run.code or run.math else re.findall(r'[ \t\r\n]+|[^ \t\r\n]+', run.text)
            for piece in pieces:
                if not run.code and not run.math and piece.isspace():
                    if word:
                        groups.append(('word', word))
                        word = []
                    pending_space = True
                else:
                    if pending_space:
                        groups.append(('space', [replace(run, text=' ')]))
                        pending_space = False
                    word.append(replace(run, text=piece))
        if word:
            groups.append(('word', word))
        rows, row, used, space = [], [], 0.0, False
        widths = []
        for kind, parts in groups:
            if kind == 'break':
                rows.append(row)
                widths.append(used)
                row, used, space = [], 0.0, False
            elif kind == 'space':
                space = bool(row)
            else:
                length = sum(math_image(r)[1] if r.math else
                             _measure(r.text, font['mono'] if r.code else face, points,
                                      r.bold or bold, r.italic) for r in parts)
                gap = _measure(' ', face, points) if space else 0
                # A little slack accounts for differences in Graphviz/Pillow metrics.
                if wrap and row and used + gap + length > available * .94:
                    rows.append(row)
                    widths.append(used)
                    row, used, space = [], 0.0, False
                    gap = 0
                if space:
                    row.append(('&#160;', row[-1][1] and parts[0].highlight))
                row.extend((math_image(r)[0] if r.math else run_html(r, r.text, points, bold, ink), r.highlight) for r in parts)
                used += gap + length
                space = False
        if row or not rows:
            rows.append(row)
            widths.append(used)
        def line_table(lines):
            spacer = (f'<TR><TD HEIGHT="{line_spacing}" CELLPADDING="0"></TD></TR>'
                      if line_spacing else '')
            return (f'<TABLE BORDER="0" CELLBORDER="0" CELLSPACING="0" CELLPADDING="0" ALIGN="{align}">'
                    + spacer.join(lines) + '</TABLE>')

        if math_images:
            # Graphviz permits IMG only inside its own TD. Keep equations atomic
            # during wrapping and place text and math in adjacent cells.
            equations = {value for value, _ in math_images.values()}
            lines = []
            for row in rows:
                cells = []
                for value, marked in row or [('&#160;', False)]:
                    is_math = value in equations
                    if cells and not is_math and not cells[-1][2] and cells[-1][1] == marked:
                        cells[-1][0] += value
                    else:
                        cells.append([value, marked, is_math])
                content = ''.join('<TD ALIGN="LEFT" VALIGN="MIDDLE" CELLPADDING="0"'
                                  + (' BGCOLOR="#fff2a8"' if marked else '') + '>' + value + '</TD>'
                                  for value, marked, _ in cells)
                # The containing list/paragraph may be much wider than this
                # line. Keep its cells at intrinsic size so Graphviz cannot
                # stretch the image cell and push adjacent punctuation away.
                line = (f'<TABLE BORDER="0" CELLBORDER="0" CELLSPACING="0" '
                        f'CELLPADDING="0" ALIGN="{align}"><TR>' + content + '</TR></TABLE>')
                try:
                    line = _natural_table(line, face, points, foreground, slack=0)
                except ValueError as exc:
                    source_line = next((run.source_line for run in runs if run.math), None)
                    raise body.error(str(exc), source_line) from exc
                lines.append(f'<TR><TD ALIGN="{align}" CELLPADDING="0">{line}</TD></TR>')
            return line_table(lines)

        if any(marked for row in rows for _, marked in row):
            # Graphviz FONT has no background attribute. Group adjacent marked
            # runs into table cells, retaining the same word wrapping as prose.
            lines = []
            for row, row_width in zip(rows, widths):
                cells = []
                for value, marked in row or [('&#160;', False)]:
                    if cells and cells[-1][1] == marked:
                        cells[-1][0] += value
                    else:
                        cells.append([value, marked])
                content = ''.join(
                    '<TD ALIGN="LEFT"' + (' BGCOLOR="#fff2a8"' if marked else '') + '>' + value + '</TD>'
                    for value, marked in cells)
                lines.append(f'<TR><TD ALIGN="{align}"><TABLE BORDER="0" CELLBORDER="0" '
                             f'FIXEDSIZE="TRUE" WIDTH="{max(1, math.ceil(row_width * 1.12 + 4))}" HEIGHT="{math.ceil(points * 1.5)}" '
                             f'CELLSPACING="0" CELLPADDING="0" ALIGN="{align}"><TR>' + content + '</TR></TABLE></TD></TR>')
            return line_table(lines)
        if line_spacing:
            return line_table([
                f'<TR><TD ALIGN="{align}" CELLPADDING="0">'
                + (''.join(value for value, _ in row) or '&#160;') + '</TD></TR>'
                for row in rows
            ])
        # Graphviz aligns the line *preceding* BR, including the final line.
        return ''.join((''.join(value for value, _ in row) or '&#160;')
                       + f'<BR ALIGN="{align}"/>' for row in rows)

    def table(rows, border=0, padding=3):
        return f'<TABLE BORDER="{border}" CELLBORDER="0" CELLSPACING="0" CELLPADDING="{padding}" ALIGN="LEFT">' + ''.join(rows) + '</TABLE>'

    def textrow(value):
        return '<TR><TD ALIGN="LEFT">' + value + '</TD></TR>'

    def image(path, available, line, constrain=True, pixel_scale=1):
        try:
            with Image.open(path) as img:
                img.load()
                if constrain and (img.width > available * pixel_scale or img.height > 900 * pixel_scale):
                    img.thumbnail((max(1, int(available * pixel_scale)), int(900 * pixel_scale)))
                    # Copy into the session: never resize an author's source image.
                    key = hashlib.sha256((str(path) + str(available) + (str(pixel_scale) if pixel_scale != 1 else '')).encode()).hexdigest()[:16]
                    target = temporary() / ('md-image-' + key + '.png')
                    img.save(target)
                    path = target
        except (OSError, ValueError) as exc:
            raise body.error(f'cannot read image {path}: {exc}', line) from exc
        return '<IMG SRC="%s"/>' % escape(str(path), quote=True)

    heading_number = 0

    def render(items, available, item_content=False):
        nonlocal heading_number
        rows = []
        for block in items:
            kind = block.kind
            ink = None
            if kind == 'heading':
                heading_number += 1
                ink = next((fontcolor[color] for positions, color in reversed(heading_colors)
                            if heading_number in positions), None)
            if kind == 'heading' and block is not blocks[0]:
                gap = max(4, round(size * 0.5))
                rows.append(f'<TR><TD HEIGHT="{gap}" CELLPADDING="0"><FONT POINT-SIZE="1">&#160;</FONT></TD></TR>')
            if kind in {'paragraph', 'heading'}:
                images = [r for r in block.runs if r.image]
                if images:
                    if len(images) != 1 or any(r.text.strip() for r in block.runs if not r.image):
                        raise body.error('images must occupy their own paragraph', block.source_line)
                    url = urlparse(images[0].image)
                    if url.scheme or url.netloc:
                        raise body.error('only local Markdown images are supported; remote images are not downloaded', block.source_line)
                    path = Path(unquote(url.path)).expanduser()
                    if not path.is_absolute():
                        base = Path(body.filename).resolve().parent if not body.filename.startswith('<') else Path.cwd()
                        path = base / path
                    rows.append('<TR><TD ALIGN="LEFT" CELLPADDING="0">' + image(path, available, block.source_line) + '</TD></TR>')
                else:
                    ratio = (1.65, 1.4, 1.2, 1.1, 1.0, 1.0)[block.level - 1] if kind == 'heading' else 1
                    rows.append(textrow(wrapped(block.runs, available, round(size * ratio), kind == 'heading', ink=ink)))
            elif kind == 'image_attachment':
                try:
                    parts = shlex.split(block.source)
                    if len(parts) != 1:
                        raise ValueError('image attachments need one local path; quote paths containing spaces')
                    spec = parts[0]
                    source, scale = ParseImageTransformSpec(spec)

                    def local_attachment(filename):
                        url = urlparse(filename)
                        if url.scheme or url.netloc:
                            raise ValueError('only local image attachments are supported')
                        path = Path(filename).expanduser()
                        if not path.is_absolute():
                            base = Path(body.filename).resolve().parent if not body.filename.startswith('<') else Path.cwd()
                            path = base / path
                        return str(path)

                    if block.language != 'img' or scale is not None:
                        path = RenderTransformedImage(spec, block.language, local_attachment,
                                                      tmpdirs, tempfile)
                    else:
                        path = local_attachment(source)
                except (OSError, ValueError) as exc:
                    raise body.error(str(exc), block.source_line) from exc
                content = image(Path(path), available, block.source_line, constrain=wrap)
                rows.append('<TR><TD ALIGN="LEFT" CELLPADDING="0">' + content + '</TD></TR>')
            elif kind == 'math_block':
                try:
                    path = RenderMathImage(block.source, temporary(), size=size,
                                           color=foreground, display=True)
                except ValueError as exc:
                    raise body.error(str(exc), block.source_line) from exc
                content = image(path, available, block.source_line, constrain=wrap, pixel_scale=MATH_PIXELS_PER_POINT)
                rows.append('<TR><TD ALIGN="LEFT" CELLPADDING="3">' + content + '</TD></TR>')
            elif kind == 'hr':
                # A separate tiny table guarantees legal HR placement even at EOF.
                # Empty cells avoid inheriting a full text line's height from
                # the surrounding font; all rule spacing is explicit.
                rows.append('<TR><TD ALIGN="LEFT" CELLPADDING="0">'
                            '<TABLE BORDER="0" CELLBORDER="0" CELLSPACING="0" CELLPADDING="0">'
                            '<TR><TD HEIGHT="1"></TD></TR><HR/>'
                            '<TR><TD HEIGHT="1"></TD></TR></TABLE></TD></TR>')
            elif kind in {'fence', 'code_block'}:
                directory = temporary()
                is_mermaid = kind == 'fence' and block.language.lower() == 'mermaid'
                is_svgbob = kind == 'fence' and block.language.lower() == 'svgbob'
                natural_diagram = (is_mermaid or is_svgbob) and (body.diagram or not wrap)
                alignment = mermaid_align.upper() if is_mermaid else 'LEFT'
                if is_mermaid:
                    try:
                        options = ParseMermaidFenceOptions(
                            block.fence_options, mermaid_defaults, face, foreground, diagram_colors)
                        path = RenderMermaidImage(block.source, directory,
                                                  None if natural_diagram else max(1, available),
                                                  **options)
                    except ValueError as exc:
                        raise body.error(str(exc), block.source_line) from exc
                elif is_svgbob:
                    try:
                        defaults = {
                            'stroke_width': svgbob_stroke_width, 'font_size': svgbob_font_size,
                            'fill': svgbob_fill, 'sketch': svgbob_sketch,
                            'roughness': svgbob_roughness, 'align': svgbob_align,
                        }
                        if svgbob_background is not None:
                            defaults['background'] = svgbob_background
                        options = ParseSvgbobFenceOptions(block.fence_options, defaults)
                        alignment = options.pop('align').upper()
                        path = RenderSvgbobImage(block.source, directory, foreground=foreground, **options)
                    except ValueError as exc:
                        raise body.error(str(exc), block.source_line) from exc
                else:
                    try:
                        highlights, _ = ExtractCodeHighlights(block.fence_options)
                    except ValueError as exc:
                        raise body.error(str(exc), block.source_line) from exc
                    path = RenderCodeImage(block.source.expandtabs(4), block.language, tmpdirs,
                                           code_theme, highlights, transparent_background=True)
                content = image(Path(path), available, block.source_line,
                                constrain=wrap and not body.diagram)
                if alignment != 'LEFT':
                    # Graphviz can change an IMG's viewport when its TD is
                    # centered directly. Align an intrinsic-size table instead,
                    # keeping the image's own cell left aligned and unscaled.
                    content = (f'<TABLE BORDER="0" CELLBORDER="0" CELLSPACING="0" '
                               f'CELLPADDING="0" ALIGN="{alignment}"><TR><TD ALIGN="LEFT" '
                               f'CELLPADDING="0">{content}</TD></TR></TABLE>')
                    try:
                        content = _natural_table(content, face, size, foreground, slack=0)
                    except ValueError as exc:
                        raise body.error(str(exc), block.source_line) from exc
                rows.append(f'<TR><TD ALIGN="{alignment}" VALIGN="MIDDLE" CELLPADDING="0">'
                            + content + '</TD></TR>')
            elif kind == 'container':
                inner_width = max(1, available - 20)
                title = wrapped(block.runs, inner_width, size, bold=True, ink='#000000')
                inner = render(block.children, inner_width)
                color = escape(block.callout, quote=True)
                rows.append(textrow(
                    '<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" '
                    f'CELLPADDING="6" COLOR="{color}" ALIGN="LEFT">'
                    f'<TR><TD ALIGN="LEFT" BGCOLOR="{color}">{title}</TD></TR>'
                    f'<TR><TD ALIGN="LEFT">{inner}</TD></TR></TABLE>'))
            elif kind == 'blockquote':
                inner = render(block.children, max(1, available - 22))
                accent = escape(fontcolor['b'], quote=True)
                rows.append(textrow(f'<TABLE BORDER="0" CELLBORDER="0" CELLSPACING="0" ALIGN="LEFT"><TR><TD BORDER="3" SIDES="L" COLOR="{accent}" CELLPADDING="8" ALIGN="LEFT">{inner}</TD></TR></TABLE>'))
            elif kind in {'bullet_list', 'ordered_list'}:
                listrows = []
                bullet = '−' if block.bullet_marker == '-' else '•'
                markers = [f'{block.start + index}.' if kind == 'ordered_list' else bullet
                           for index in range(len(block.children))]
                original_markers = list(markers)
                task_prefixes = {}
                for index, item in enumerate(block.children):
                    if kind != 'bullet_list' or not item.children or item.children[0].kind != 'paragraph' or not item.children[0].runs:
                        continue
                    first = item.children[0].runs[0]
                    task = re.match(r'^\[([ xX])\][ \t]+', first.text)
                    if task and not any((first.code, first.bold, first.italic, first.strike, first.link)):
                        task_prefixes[index] = task.end()
                        checkbox = '☑' if task.group(1).lower() == 'x' else '☐'
                        markers[index] = bullet + ' ' + checkbox
                explicit_layout = list_spacing is not None or list_indent is not None
                width_markers = markers if explicit_layout else original_markers
                marker_width = max([_measure(m, face, size) for m in width_markers] + [size]) + 2
                if list_indent is not None:
                    marker_width = max(max(_measure(m + ' ', face, size) for m in markers) + 2,
                                       list_indent - 6)
                for index, item in enumerate(block.children):
                    if index and list_spacing:
                        listrows.append(f'<TR><TD COLSPAN="2" HEIGHT="{list_spacing}" CELLPADDING="0"><FONT POINT-SIZE="1">&#160;</FONT></TD></TR>')
                    children = list(item.children)
                    marker = markers[index]
                    if index in task_prefixes:
                        first = children[0].runs[0]
                        children[0] = replace(children[0], runs=[replace(first, text=first.text[task_prefixes[index]:])] + children[0].runs[1:])
                    # Only the marked paragraph and its wrapped continuation
                    # share the callout. A blank line or nested bullet ends it.
                    highlighted = children[:1] if item.callout else children
                    content = render(highlighted, max(1, available - marker_width - 6), item_content=True)
                    content_width = (f' WIDTH="{max(1, math.ceil(available - marker_width - 6))}"'
                                     if wrap else '')
                    background = f' BGCOLOR="{item.callout}"' if item.callout else ''
                    padding = ' CELLPADDING="0"' if list_spacing is not None else ''
                    marker_label = escape(marker) + ('&#160;' if explicit_layout else '')
                    listrows.append(f'<TR><TD{background}{padding} VALIGN="TOP" ALIGN="RIGHT" WIDTH="{math.ceil(marker_width)}">{marker_label}</TD><TD{background} ALIGN="LEFT" CELLPADDING="0"{content_width}>{content}</TD></TR>')
                    if item.callout and len(children) > 1:
                        rest = render(children[1:], max(1, available - marker_width - 6), item_content=True)
                        listrows.append(f'<TR><TD></TD><TD ALIGN="LEFT" CELLPADDING="0">{rest}</TD></TR>')
                list_table = table(listrows, padding=0 if list_spacing is not None else 3)
                # Even with wrapping enabled, an unbreakable code span can
                # widen the parent. Do not let that extra width stretch a
                # shorter sibling sublist's marker column and indentation.
                try:
                    list_table = _natural_table(list_table, face, size, foreground)
                except ValueError as exc:
                    raise body.error(str(exc), block.source_line) from exc
                rows.append(textrow(list_table))
            elif kind == 'table':
                matrix = [row for section in block.children for row in section.children]
                columns = max((sum(cell.colspan for cell in row.children) for row in matrix), default=1)
                column_width = max(1, (available - 12 * columns) / columns)
                tablerows = []
                for row in matrix:
                    cells = []
                    for cell in row.children:
                        alignment = cell.align.upper() if cell.align in {'left', 'right', 'center'} else 'LEFT'
                        cell_width = column_width * cell.colspan + 12 * (cell.colspan - 1)
                        content = wrapped(cell.runs, cell_width, size, cell.kind == 'th', alignment)
                        span = f' ROWSPAN="{cell.rowspan}"' if cell.rowspan > 1 else ''
                        span += f' COLSPAN="{cell.colspan}"' if cell.colspan > 1 else ''
                        cells.append(f'<TD ALIGN="{alignment}"{span}>{content}</TD>')
                    tablerows.append('<TR>' + ''.join(cells) + '</TR>')
                border = escape(foreground, quote=True)
                rows.append(textrow(f'<TABLE BORDER="1" CELLBORDER="1" CELLSPACING="0" CELLPADDING="5" COLOR="{border}">' + ''.join(tablerows) + '</TABLE>'))
            else:
                raise body.error(f'unsupported layout block: {kind}', block.source_line)
        if not rows:
            rows.append(textrow('&#160;'))
        return table(rows, padding=0 if item_content and list_spacing is not None else 3)

    # Inherit explicit node defaults for markers as well as prose runs.
    return '<FONT FACE="%s" POINT-SIZE="%g" COLOR="%s">%s</FONT>' % (
        escape(face, quote=True), size, escape(foreground, quote=True), render(blocks, width))
