import json
import shutil
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

from graphviz_mindmaps.cli import build_runtime
from graphviz_mindmaps.model.document import RenderSession
from graphviz_mindmaps.parser.outline import ExtractMindmapBlocks
from graphviz_mindmaps.render.dot import GenDot
from graphviz_mindmaps.render.label_html import ApplyInlineBacktickBold
from graphviz_mindmaps.theme import ApplyTheme


@unittest.skipUnless(shutil.which('dot'), 'Graphviz is required')
class ArrowStyleTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(ApplyTheme, 'default')

    def render(self, root='', source='', target=''):
        block, = ExtractMindmapBlocks([
            '# Root', '\t: fname=out.jpg ' + root,
            '\t# Source', '\t\t: node arr1gt4start"Caption" arr2start ' + source,
            '\t# Target', '\t\t: node arr1end arr2end ' + target,
        ], ApplyInlineBacktickBold)
        session = RenderSession()
        with patch('graphviz_mindmaps.render.dot.WriteDot'):
            GenDot(block, SimpleNamespace(dotname='out.dot', jpgname=None), session, build_runtime('default'))
        return session.dotbuf

    def edges(self, dot):
        result = subprocess.run(['dot', '-Tjson0'], input=dot, text=True, capture_output=True, timeout=30)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertNotIn('Warning:', result.stderr)
        return json.loads(result.stdout)['edges']

    def styles(self, dot):
        arrows = [edge for edge in self.edges(dot) if edge.get('constraint') == 'false']
        return {('first' if edge.get('xlabel') else 'second'): edge['style'] for edge in arrows}

    def test_default_and_root_node_numbered_precedence(self):
        self.assertEqual({'first': 'dashed', 'second': 'dashed'}, self.styles(self.render()))
        self.assertEqual({'first': 'solid', 'second': 'solid'}, self.styles(self.render('arr_style=solid')))
        self.assertEqual({'first': 'dotted', 'second': 'dotted'},
                         self.styles(self.render('arr_style=solid', 'arr_style=dotted')))
        for attrs in ('arr_style=solid arr1_style=dotted', 'arr1_style=dotted arr_style=solid'):
            self.assertEqual({'first': 'dotted', 'second': 'solid'},
                             self.styles(self.render('arr_style=dashed', attrs)))
        self.assertEqual({'first': 'dashed', 'second': 'dashed'},
                         self.styles(self.render(target='arr_style=solid arr1_style=solid')))
        self.assertEqual({'first': 'dashed', 'second': 'dashed'}, self.styles(self.render()))

    def test_styles_render_and_compose_with_routing_color_thickness_and_captions(self):
        routes = ('routed', 'direct', 'auto') if shutil.which('gvpr') else ('routed',)
        plain = self.edges(self.render())
        for style in ('solid', 'dashed', 'dotted'):
            for route in routes:
                with self.subTest(style=style, route=route):
                    dot = self.render('arr_style=' + style + ' arr_route=' + route)
                    edges = self.edges(dot)
                    if route == 'routed':
                        self.assertEqual([edge for edge in plain if edge.get('constraint') != 'false'],
                                         [edge for edge in edges if edge.get('constraint') != 'false'])
                    for edge in edges:
                        if edge.get('constraint') != 'false':
                            self.assertEqual('tapered', edge['style'])
                        elif edge.get('xlabel'):
                            expected = next(edge for edge in plain if edge.get('xlabel'))
                            for attribute in ('color', 'penwidth', 'xlabel', 'arrowhead'):
                                self.assertEqual(expected[attribute], edge[attribute])
                            self.assertEqual(style, edge['style'])
                    result = subprocess.run(['dot', '-Tsvg'], input=dot, text=True,
                                            capture_output=True, timeout=30)
                    self.assertEqual(0, result.returncode, result.stderr)
                    self.assertNotIn('Warning:', result.stderr)
                    groups = [group for group in ET.fromstring(result.stdout).iter('{http://www.w3.org/2000/svg}g')
                              if group.get('class') == 'edge' and
                              group.find('{http://www.w3.org/2000/svg}title').text == 'node101->node102']
                    self.assertEqual(2, len(groups))
                    for group in groups:
                        path = group.find('{http://www.w3.org/2000/svg}path')
                        self.assertEqual(style != 'solid', 'stroke-dasharray' in path.attrib)

    def test_invalid_styles_fail_before_rendering(self):
        for value in ('""', 'invis', 'bold', 'invalid'):
            for root, attrs in (('arr_style=' + value, ''), ('', 'arr_style=' + value),
                                ('', 'arr1_style=' + value)):
                with self.subTest(value=value, root=root, attrs=attrs), self.assertRaisesRegex(ValueError, 'arrow style'):
                    self.render(root, attrs)
