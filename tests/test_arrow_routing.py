import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PIL import Image

from graphviz_mindmaps.cli import build_runtime
from graphviz_mindmaps.execute.image import RenderDotImage
from graphviz_mindmaps.model.document import RenderSession
from graphviz_mindmaps.parser.outline import ExtractMindmapBlocks
from graphviz_mindmaps.render.arrow_routing import (
    ParseArrowRoute, PrepareArrowRoutes, _direct_edges, _label_box, _node_geometry,
    _parse_layout_json, _run, _segment_hits_box, _solid_html_rules,
)
from graphviz_mindmaps.render.dot import GenDot
from graphviz_mindmaps.render.label_html import ApplyInlineBacktickBold
from graphviz_mindmaps.theme import ApplyTheme


class ArrowRouteAttributeTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(ApplyTheme, 'default')

    def render(self, root='', source='', target=''):
        block, = ExtractMindmapBlocks([
            '# Root', '\t: fname=out.jpg ' + root,
            '\t# Source', '\t\t: node arr1start"First" arr2start ' + source,
            '\t# Target', '\t\t: node arr1end arr2end ' + target,
        ], ApplyInlineBacktickBold)
        session = RenderSession()
        with patch('graphviz_mindmaps.render.dot.WriteDot'), patch(
            'graphviz_mindmaps.render.dot.PrepareArrowRoutes', side_effect=lambda text: text,
        ):
            GenDot(block, SimpleNamespace(dotname='out.dot', jpgname=None), session, build_runtime('default'))
        return [line for line in session.dotbuf.splitlines() if line.startswith('node101 -> node102')]

    def test_root_node_and_numbered_overrides_are_order_independent(self):
        self.assertTrue(all('gvmm_arr_route' not in line for line in self.render()))
        self.assertTrue(all('gvmm_arr_route="direct"' in line for line in self.render('arr_route=direct')))
        self.assertTrue(all('gvmm_arr_route' not in line for line in
                            self.render('arr_route=direct', 'arr_route=routed')))
        for attrs in ('arr1_route=routed arr_route=auto', 'arr_route=auto arr1_route=routed'):
            lines = self.render('arr_route=direct', attrs)
            self.assertEqual(1, sum('gvmm_arr_route="auto"' in line for line in lines))
            self.assertEqual(1, sum('gvmm_arr_route' not in line for line in lines))
            self.assertIn('gvmm_arr_key="node101_2"', next(line for line in lines if 'gvmm_arr_route' in line))
        self.assertTrue(all('gvmm_arr_route' not in line for line in self.render(target='arr_route=direct')))
        self.assertEqual(self.render(), self.render())

    def test_invalid_modes_fail_before_rendering(self):
        for value in ('line', '', 'false', 'directly'):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'arrow route'):
                ParseArrowRoute(value)
        for root, attrs in (('arr_route=invalid', ''), ('', 'arr_route=invalid'), ('', 'arr1_route=invalid')):
            with self.subTest(root=root, attrs=attrs), self.assertRaisesRegex(ValueError, 'arrow route'):
                self.render(root, attrs)

    @unittest.skipUnless(shutil.which('dot') and shutil.which('gvpr'), 'Graphviz dot/gvpr are required')
    def test_code_and_markdown_nodes_render_through_the_image_pipeline(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory, 'map.png')
            block, = ExtractMindmapBlocks([
                '# Root', '\t: fname=map.png notitle arr_route=direct',
                '\t# Code', '\t\t: code python noheader arr1start"Example"',
                '\t\t: value = 1',
                '\t# Markdown', '\t\t: md noheader arr1end', '\t\t: **Target** text.',
            ], ApplyInlineBacktickBold)
            GenDot(block, SimpleNamespace(dotname=None, jpgname=str(output), scale=None, preview=False),
                   RenderSession(), build_runtime('default'))
            with Image.open(output) as image:
                image.load()
                self.assertGreater(image.width, 100)
                self.assertGreater(image.height, 30)


class ArrowRouteGeometryTests(unittest.TestCase):
    def test_geometry_copy_changes_only_html_rule_styles(self):
        source = ('digraph { a[style="dashed",label=<<TABLE STYLE="rounded,dotted">'
                  '<TR><TD STYLE="dashed">dashed and dotted</TD></TR></TABLE>>];'
                  'a -> b[style="dotted"]; }')
        geometry = _solid_html_rules(source)
        self.assertIn('TABLE STYLE="rounded,solid"', geometry)
        self.assertIn('TD STYLE="solid">dashed and dotted', geometry)
        self.assertIn('a[style="dashed"', geometry)
        self.assertIn('a -> b[style="dotted"]', geometry)

    def test_native_crash_reports_signal_when_stderr_is_empty(self):
        with patch('graphviz_mindmaps.render.arrow_routing.subprocess.run',
                   return_value=SimpleNamespace(returncode=-11, stderr='', stdout='')):
            with self.assertRaisesRegex(RuntimeError, 'dot -Tjson.*SIGSEGV'):
                _run(['dot', '-Tjson'], 'digraph {}')

    def test_corrupt_graphviz_style_metadata_does_not_change_labels_or_attributes(self):
        label = 'Example → č'
        source = {'objects': [{'label': label, 'style': 'dashed',
                               '_draw_': [{'op': 'S', 'style': '__BROKEN_STYLE__'},
                                          {'op': 'F', 'size': 16},
                                          {'op': 'T', 'text': label, 'width': 80}]}]}
        raw = json.dumps(source, ensure_ascii=False).encode().replace(
            b'__BROKEN_STYLE__', b'dashed(\x89PNG\\r\\n\x1a\\n)')
        with self.assertRaises((UnicodeDecodeError, json.JSONDecodeError)):
            json.loads(raw)
        repaired = _parse_layout_json(raw)['objects'][0]
        self.assertEqual(label, repaired['label'])
        self.assertEqual('dashed', repaired['style'])
        self.assertEqual('', repaired['_draw_'][0]['style'])
        self.assertEqual(source['objects'][0]['_draw_'][1:], repaired['_draw_'][1:])

    def test_auto_uses_node_bounds_and_ignores_clusters_and_endpoints(self):
        def node(number, x, y, **attrs):
            return dict(_gvid=number, pos=f'{x},{y}', width='1', height='1', **attrs)
        edge = dict(tail=1, head=2, gvmm_arr_route='auto', gvmm_arr_key='node101_1')
        data = dict(objects=[node(1, 0, 0), node(2, 200, 0), dict(_gvid=0, bb='0,0,500,500')], edges=[edge])
        self.assertEqual({'node101_1'}, _direct_edges(data))
        data['objects'].append(node(3, 100, 0))
        self.assertEqual(set(), _direct_edges(data))
        data['objects'][-1]['style'] = 'invis'
        self.assertEqual({'node101_1'}, _direct_edges(data))
        data['objects'][-1]['style'] = ''
        edge['gvmm_arr_route'] = 'direct'
        self.assertEqual({'node101_1'}, _direct_edges(data))
        edge['head'] = 1
        self.assertEqual(set(), _direct_edges(data))
        for start, end in (((0, 0), (200, 0)), ((100, -100), (100, 100)), ((0, -100), (200, 100))):
            self.assertTrue(_segment_hits_box(start, end, (90, -10, 110, 10)))
        self.assertFalse(_segment_hits_box((0, 20), (200, 20), (90, -10, 110, 10)))

    def test_routed_graphs_have_no_extra_graphviz_passes(self):
        with patch('graphviz_mindmaps.render.arrow_routing.subprocess.run', side_effect=AssertionError('unexpected layout')):
            self.assertEqual('digraph { a -> b; }', PrepareArrowRoutes('digraph { a -> b; }'))

    def test_missing_gvpr_reports_required_tool(self):
        with patch('graphviz_mindmaps.render.arrow_routing.shutil.which', return_value=None):
            with self.assertRaisesRegex(RuntimeError, 'gvpr'):
                PrepareArrowRoutes('digraph { a -> b[gvmm_arr_route="direct"]; }')


@unittest.skipUnless(shutil.which('dot') and shutil.which('gvpr'), 'Graphviz dot/gvpr are required')
class NativeArrowRoutingTests(unittest.TestCase):
    def test_dashed_and_dotted_html_rules_survive_native_routing(self):
        for style in ('dashed', 'dotted'):
            with self.subTest(style=style):
                source = self.source().replace('label="Source"',
                    'label=<<TABLE BORDER="0"><TR><TD>First</TD></TR>'
                    '<TR><TD BORDER="1" SIDES="B" STYLE="%s"> </TD></TR>'
                    '<TR><TD>Second</TD></TR></TABLE>>' % style)
                with patch('graphviz_mindmaps.render.arrow_routing._run', wraps=_run) as run:
                    prepared = PrepareArrowRoutes(source)
                geometry_calls = [call.args[1] for call in run.call_args_list
                                  if '-Tjson' in call.args[0]]
                self.assertEqual(2, len(geometry_calls))
                for geometry in geometry_calls:
                    self.assertNotIn('STYLE="%s"' % style, geometry)
                    self.assertIn('layout=nop2', geometry)
                self.assertIn('STYLE="%s"' % style, prepared)
                before = self.layout(_solid_html_rules(source))
                after = self.layout(_solid_html_rules(prepared))
                self.assertEqual({node['name']: node.get('pos') for node in before['objects']},
                                 {node['name']: node.get('pos') for node in after['objects']})
                self.assert_straight(next(edge for edge in after['edges'] if edge.get('id') == 'cross'))
                result = subprocess.run(['dot', '-Tsvg'], input=prepared, text=True,
                                        capture_output=True, timeout=30)
                self.assertEqual(0, result.returncode, result.stderr)
                self.assertNotIn('Warning:', result.stderr)
                self.assertIn('stroke-dasharray=', result.stdout)

    def source(self, mode='direct', parallel=False):
        second = ('node101 -> node103[id="second",constraint=false,gvmm_arr_route="direct",'
                  'gvmm_arr_key="node101_2",xlabel="Second"];' if parallel else '')
        return '''digraph { rankdir=LR; splines=true; node[shape=box];
            subgraph cluster_group { label="Group"; node101[label="Source"]; node102[label="Middle\\nobstacle"]; }
            node103[label=<<TABLE BORDER="0"><TR><TD>Target</TD></TR></TABLE>>];
            node101 -> node102[id="tree1"];
            node102 -> node103[id="tree2"];
            node103 -> node101[id="routed",constraint=false,xlabel="Keep label"];
            node101 -> node103[id="cross",constraint=false,gvmm_arr_route="%s",gvmm_arr_key="node101_1",
                arrowhead=vee,style=dashed,color="#123456",penwidth=3,
                xlabel=<<FONT COLOR="#B30000">Example</FONT>>]; %s }''' % (mode, second)

    def layout(self, source):
        result = subprocess.run(['dot', '-Tjson'], input=source, text=True, capture_output=True, timeout=30)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertNotIn('Warning:', result.stderr)
        return json.loads(result.stdout)

    def assert_straight(self, edge):
        points = []
        for value in edge['pos'].split():
            if value.startswith('e,'):
                value = value[2:]
            points.append(tuple(map(float, value.split(','))))
        first, last = points[0], points[-1]
        length = math.dist(first, last)
        self.assertGreater(length, 0)
        for x, y in points:
            distance = abs((last[0] - first[0]) * (y - first[1]) -
                           (last[1] - first[1]) * (x - first[0])) / length
            self.assertLess(distance, .03)

    def test_direct_and_parallel_edges_preserve_layout_tree_paths_and_styles(self):
        for parallel in (False, True):
            with self.subTest(parallel=parallel):
                source = self.source(parallel=parallel)
                original = self.layout(source)
                prepared = PrepareArrowRoutes(source)
                final = self.layout(prepared)
                self.assertEqual({node['name']: (node.get('pos'), node.get('bb')) for node in original['objects']},
                                 {node['name']: (node.get('pos'), node.get('bb')) for node in final['objects']})
                before = {edge['id']: edge for edge in original['edges']}
                after = {edge['id']: edge for edge in final['edges']}
                for key in ('tree1', 'tree2', 'routed'):
                    self.assertEqual(before[key]['pos'], after[key]['pos'])
                    self.assertEqual(before[key].get('xlp'), after[key].get('xlp'))
                for key in ('cross', 'second') if parallel else ('cross',):
                    self.assert_straight(after[key])
                    self.assertTrue(after[key].get('xlp'))
                    caption = _label_box(after[key])
                    for _, bounds, invisible in _node_geometry(final).values():
                        if not invisible:
                            self.assertFalse(caption[0] < bounds[2] and caption[2] > bounds[0] and
                                             caption[1] < bounds[3] and caption[3] > bounds[1])
                for attribute in ('arrowhead', 'style', 'color', 'penwidth', 'xlabel'):
                    self.assertEqual(before['cross'][attribute], after['cross'][attribute])
                self.assertIn('nop2', prepared)

    def test_auto_routes_obstructed_segments_and_straightens_clear_segments(self):
        blocked = self.source(mode='auto')
        original = self.layout(blocked)
        preserved = self.layout(PrepareArrowRoutes(blocked))
        self.assertEqual([edge['pos'] for edge in original['edges']],
                         [edge['pos'] for edge in preserved['edges']])
        clear = blocked.replace('node101_1', 'node102_1').replace(
            'node101 -> node103[id="cross"', 'node102 -> node103[id="cross"')
        prepared = PrepareArrowRoutes(clear)
        edge = next(edge for edge in self.layout(prepared)['edges'] if edge['id'] == 'cross')
        self.assert_straight(edge)

    def test_positioned_dot_keeps_images_and_renders_png_and_jpeg(self):
        with tempfile.TemporaryDirectory() as directory:
            photo = Path(directory, 'photo.png')
            Image.new('RGB', (40, 20), '#789abc').save(photo)
            source = self.source().replace('label="Source"',
                'label=<<TABLE BORDER="0"><TR><TD><IMG SRC="%s"/></TD></TR></TABLE>>' % photo)
            prepared = PrepareArrowRoutes(source)
            self.assertIn(str(photo), prepared)
            for suffix in ('png', 'jpg'):
                output = Path(directory, 'result.' + suffix)
                RenderDotImage(prepared, str(output), [])
                with Image.open(output) as image:
                    image.load()
                    self.assertGreater(image.width, 40)
                    self.assertGreater(image.height, 20)
