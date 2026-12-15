"""Route selected cross-arrows after DOT has fixed the mindmap layout."""
import json
import math
from pathlib import Path
import re
import shutil
import signal
import subprocess
import tempfile


def ParseArrowRoute(value):
    value = str(value).strip().lower()
    if value not in {'routed', 'direct', 'auto'}:
        raise ValueError('arrow route must be routed, direct, or auto')
    return value


def ParseArrowStyle(value):
    value = str(value).strip().lower()
    if value not in {'solid', 'dashed', 'dotted'}:
        raise ValueError('arrow style must be solid, dashed, or dotted')
    return value


def _run(command, source):
    try:
        result = subprocess.run(command, input=source, text=True, capture_output=True)
    except OSError as exc:
        raise RuntimeError('cannot run cross-arrow routing: %s' % exc) from exc
    if result.returncode:
        detail = result.stderr.strip()
        if result.returncode < 0:
            detail = '%s%s' % (signal.Signals(-result.returncode).name,
                               ': ' + detail if detail else '')
        elif not detail:
            detail = 'exit status %s' % result.returncode
        raise RuntimeError('cross-arrow routing failed (%s): %s' %
                           (' '.join(command[:2]), detail))
    return result.stdout


def _parse_layout_json(raw):
    # Graphviz 2.43 can emit binary garbage/control bytes in S drawing
    # operations for dashed/dotted HTML table rules. Routing only needs
    # geometry and F/T text metrics. Drop the unused style payloads before
    # decoding; the original DOT (and its actual styles/labels) stays intact.
    raw = re.sub(rb'("op"\s*:\s*"S"\s*,\s*"style"\s*:\s*")(?:[^"\\]|\\.)*(")',
                 rb'\1\2', raw, flags=re.DOTALL)
    return json.loads(raw.decode('utf-8'))


def _solid_html_rules(source):
    """Avoid Graphviz's broken JSON drawing operations for HTML rules."""
    return re.sub(r'(<(?:TD|TABLE)\b[^<>]*?\bSTYLE\s*=\s*")([^"]*)(")',
                  lambda match: match[1] + re.sub(r'\b(?:dashed|dotted)\b', 'solid',
                                                  match[2], flags=re.IGNORECASE) + match[3],
                  source, flags=re.IGNORECASE)


def _segment_hits_box(start, end, bounds):
    lower, upper = 0.0, 1.0
    for axis in (0, 1):
        delta = end[axis] - start[axis]
        minimum, maximum = bounds[axis], bounds[axis + 2]
        if abs(delta) < 1e-12:
            if not minimum <= start[axis] <= maximum:
                return False
        else:
            a, b = sorted(((minimum - start[axis]) / delta,
                           (maximum - start[axis]) / delta))
            lower, upper = max(lower, a), min(upper, b)
            if lower > upper:
                return False
    return True


def _node_geometry(layout):
    nodes = {}
    for node in layout.get('objects', []):
        if not all(key in node for key in ('pos', 'width', 'height')):
            continue  # Cluster bounding boxes are not node obstacles.
        x, y = map(float, node['pos'].rstrip('!').split(','))
        half_w, half_h = float(node['width']) * 36 + 2, float(node['height']) * 36 + 2
        nodes[node['_gvid']] = ((x, y), (x - half_w, y - half_h, x + half_w, y + half_h),
                                'invis' in node.get('style', '').split(','))
    return nodes


def _clear_segment(nodes, edge, start, end):
    return not any(_segment_hits_box(start, end, bounds)
                   for number, (_, bounds, invisible) in nodes.items()
                   if number not in {edge['tail'], edge['head']} and not invisible)


def _direct_edges(layout):
    nodes = _node_geometry(layout)
    selected = set()
    for edge in layout.get('edges', []):
        mode = edge.get('gvmm_arr_route')
        if mode not in {'direct', 'auto'} or edge['tail'] == edge['head']:
            continue
        key = edge.get('gvmm_arr_key', '')
        if not re.fullmatch(r'node[0-9]+_[0-9]+', key):
            raise RuntimeError('invalid cross-arrow routing identifier')
        if mode == 'direct':
            selected.add(key)
        elif edge['tail'] in nodes and edge['head'] in nodes:
            start, end = nodes[edge['tail']][0], nodes[edge['head']][0]
            if _clear_segment(nodes, edge, start, end):
                selected.add(key)
    return selected


def _position_points(position):
    values = position.split()
    tip = None
    if values and values[0].startswith('e,'):
        tip = tuple(map(float, values.pop(0)[2:].split(',')))
    points = [tuple(map(float, value.split(','))) for value in values]
    if len(points) < 2 or any(len(point) != 2 for point in points):
        raise RuntimeError('Graphviz did not return cross-arrow endpoints')
    return tip, points


def _straight_position(position):
    """Keep Graphviz's clipped endpoints and straighten its control points."""
    tip, points = _position_points(position)
    start, old_end = points[0], points[-1]
    finish = tip or old_end
    length = math.hypot(finish[0] - start[0], finish[1] - start[1])
    if length < 1e-9:
        return position
    arrow_length = math.dist(finish, old_end) if tip else 0
    fraction = max(0, length - arrow_length) / length
    end = tuple(start[i] + (finish[i] - start[i]) * fraction for i in (0, 1))
    controls = [tuple(start[i] + (end[i] - start[i]) * t for i in (0, 1))
                for t in (0, 1 / 3, 2 / 3, 1)]
    if not all(math.isfinite(value) for point in [finish, *controls] for value in point):
        raise RuntimeError('Graphviz returned non-finite cross-arrow coordinates')
    return (('e,%.6f,%.6f ' % tip) if tip else '') + ' '.join('%.6f,%.6f' % point for point in controls)


def _text_bounds(operations):
    size = 14
    rectangles = []
    for operation in operations:
        if operation['op'] == 'F':
            size = operation['size']
        elif operation['op'] == 'T':
            x, y = operation['pt']
            width = operation['width']
            left = x - {'l': 0, 'c': .5, 'r': 1}[operation['align']] * width
            rectangles.append((left, y - size * .25, left + width, y + size))
    if not rectangles:
        return None
    return (min(r[0] for r in rectangles), min(r[1] for r in rectangles),
            max(r[2] for r in rectangles), max(r[3] for r in rectangles))


def _label_box(edge):
    bounds = _text_bounds(edge.get('_ldraw_', []))
    center = edge.get('xlp') or edge.get('lp')
    if not bounds or not center:
        return None
    x, y = map(float, center.split(','))
    width, height = bounds[2] - bounds[0] + 6, bounds[3] - bounds[1] + 6
    return x - width / 2, y - height / 2, x + width / 2, y + height / 2


def _place_caption(edge, position, obstacles):
    bounds = _text_bounds(edge.get('_ldraw_', []))
    if not bounds or not edge.get('xlabel'):
        return ''
    width, height = bounds[2] - bounds[0] + 6, bounds[3] - bounds[1] + 6
    tip, points = _position_points(position)
    start, end = points[0], tip or points[-1]
    length = math.dist(start, end)
    normal = ((-(end[1] - start[1]) / length, (end[0] - start[0]) / length)
              if length > 1e-9 else (0, 1))
    for level in range(13):
        offset = (height / 2 + 6) * 2 ** level
        for fraction in (.5, .35, .65, .2, .8):
            for sign in (1, -1):
                x, y = (start[i] + (end[i] - start[i]) * fraction + normal[i] * offset * sign
                        for i in (0, 1))
                box = (x - width / 2, y - height / 2, x + width / 2, y + height / 2)
                if not any(box[0] < other[2] and box[2] > other[0] and
                           box[1] < other[3] and box[3] > other[1] for other in obstacles):
                    obstacles.append(box)
                    return '%.6f,%.6f' % (x, y)
    # All nearby candidates are obstructed: use clear space above the graph.
    x = (start[0] + end[0]) / 2
    y = max(other[3] for other in obstacles) + height + 6
    obstacles.append((x - width / 2, y - height / 2, x + width / 2, y + height / 2))
    return '%.6f,%.6f' % (x, y)


def PrepareArrowRoutes(source):
    if not re.search(r'\bgvmm_arr_route="(?:direct|auto)"', source):
        return source
    if not shutil.which('gvpr'):
        raise RuntimeError('direct/auto cross-arrow routing requires gvpr from Graphviz')
    with tempfile.TemporaryDirectory(prefix='gvmm-arrows-') as directory:
        dot_path, json_path = Path(directory, 'layout.dot'), Path(directory, 'layout.json')

        def layout(text):
            if _solid_html_rules(text) != text:
                # Graphviz 2.43's JSON renderer can segfault before producing
                # any bytes for dashed/dotted HTML rules. Keep the actual DOT
                # intact; collect geometry from a safe, already positioned copy.
                _run(['dot', '-Tdot', '-o', str(dot_path)], text)
                geometry = _solid_html_rules(dot_path.read_text())
                end = geometry.rfind('}')
                geometry = (geometry[:end] + '\ngraph[layout=nop2,notranslate=true];\n'
                            + geometry[end:])
                _run(['dot', '-Tjson', '-o', str(json_path)], geometry)
            else:
                # Without HTML rule styles both formats share one layout pass.
                _run(['dot', '-Tdot', '-o', str(dot_path), '-Tjson', '-o', str(json_path)], text)
            return dot_path.read_text(), _parse_layout_json(json_path.read_bytes())

        positioned, data = layout(source)
        selected = _direct_edges(data)
        if not selected:
            # Reuse the completed layout even when every auto arrow is blocked.
            return _run(['gvpr', '-c', 'BEG_G { $.layout="nop2"; $.notranslate="true"; }'], positioned)
        original = {edge.get('gvmm_arr_key'): edge for edge in data.get('edges', [])
                    if edge.get('gvmm_arr_key') in selected}
        conditions = ' || '.join('gvmm_arr_key==%s' % json.dumps(key) for key in sorted(selected))
        script = ('BEG_G { $.layout="nop2"; $.splines="line"; $.notranslate="true"; } '
                  'E[%s] { $.pos=""; $.xlp=""; }' % conditions)
        rerouted = _run(['gvpr', '-c', script], positioned)
        positioned, data = layout(rerouted)

        # Even splines=line can curve parallel edges. Linearize only selected
        # paths, keeping their native shape clipping and arrowhead clearance.
        plans = []
        nodes = _node_geometry(data)
        for edge in data.get('edges', []):
            if edge.get('gvmm_arr_key') in selected:
                position = _straight_position(edge['pos'])
                label_position = ''
                if edge.get('gvmm_arr_route') == 'auto':
                    tip, points = _position_points(position)
                    if not _clear_segment(nodes, edge, points[0], tip or points[-1]):
                        previous = original[edge['gvmm_arr_key']]
                        position, label_position = previous['pos'], previous.get('xlp', '')
                plans.append((edge, position, label_position))
        fallback = {edge['gvmm_arr_key'] for edge, _, label in plans if label}
        obstacles = [bounds for _, bounds, invisible in nodes.values() if not invisible]
        for node in data.get('objects', []):
            if 'bb' in node:  # Keep captions clear of cluster titles too.
                box = _text_bounds(node.get('_ldraw_', []))
                if box:
                    obstacles.append(box)
        for edge in data.get('edges', []):
            key = edge.get('gvmm_arr_key')
            if key not in selected or key in fallback:
                box = _label_box(original[key] if key in fallback else edge)
                if box:
                    obstacles.append(box)
        edits = []
        for edge, position, label_position in plans:
            if not label_position:
                label_position = _place_caption(edge, position, obstacles)
            edits.append('E[gvmm_arr_key==%s] { $.pos=%s; $.xlp=%s; }' %
                         (json.dumps(edge['gvmm_arr_key']), json.dumps(position), json.dumps(label_position)))
        return _run(['gvpr', '-c', ' '.join(edits)], positioned)
