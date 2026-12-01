import shutil
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from graphviz_mindmaps.cli import build_runtime
from graphviz_mindmaps.model.document import RenderSession
from graphviz_mindmaps.parser.outline import ExtractMindmapBlocks
from graphviz_mindmaps.render.colors import ResolveGraphvizColorShade, _graphviz_rgb
from graphviz_mindmaps.render.dot import GenDot
from graphviz_mindmaps.render.label_html import ApplyInlineBacktickBold
from graphviz_mindmaps.theme import ApplyTheme


@unittest.skipUnless(shutil.which('dot'), 'Graphviz is required')
class ColorShadeTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(ApplyTheme, 'default')

    def test_graphviz_numbered_colors_and_channel_clamping(self):
        for value, expected in (
            ('10indianred1', '#ff7474'), ('20-gold1', '#ebc300'),
            ('50-gold2', '#bc9700'), ('0gold1', '#ffd700'),
            ('999gold1', '#ffffff'), ('999-gold2', '#000000'),
            ('10INDIANRED1', '#ff7474'),
        ):
            with self.subTest(value=value):
                self.assertEqual(expected, ResolveGraphvizColorShade(value))
        for literal in ('gold1', 'indianred1', '#123456', '#12345678', 'transparent',
                        'cgreen10', 'cyello-20'):
            self.assertEqual(literal, ResolveGraphvizColorShade(literal))

    def test_named_color_lookups_are_cached_and_invalid_names_fail(self):
        _graphviz_rgb.cache_clear()
        self.addCleanup(_graphviz_rgb.cache_clear)
        with patch('graphviz_mindmaps.render.colors.subprocess.run', wraps=subprocess.run) as render:
            ResolveGraphvizColorShade('10gold1')
            ResolveGraphvizColorShade('20-GOLD1')
            self.assertEqual(1, render.call_count)
        with self.assertRaisesRegex(ValueError, 'unknown Graphviz color'):
            ResolveGraphvizColorShade('10notarealcolor')

    def render(self, child_attrs, root_attrs='', theme='default', root_md=False):
        lines = ['# Root', '\t: fname=out.jpg ' + root_attrs]
        if root_md:
            lines += ['\t: Sample `code`']
        lines += ['\t# Child', '\t\t: ' + child_attrs]
        if child_attrs.startswith(('md ', 'block ')):
            lines += ['\t\t: Sample text']
        block, = ExtractMindmapBlocks(lines, ApplyInlineBacktickBold)
        session = RenderSession()
        with patch('graphviz_mindmaps.render.dot.WriteDot'):
            GenDot(block, SimpleNamespace(dotname='out.dot', jpgname=None),
                   session, build_runtime(theme))
        return session.dotbuf

    def test_shades_match_literal_hex_on_regular_block_and_markdown_nodes(self):
        shaded = 'bg=20-gold1 bc=50-gold2 fg=10indianred1'
        literal = 'bg=#ebc300 bc=#bc9700 fg=#ff7474'
        root = ('bg=50-gold2 root_bg=10indianred1 root_bc=20-gold1 '
                'root_fg=50-gold2 root_symb=star global_bc=10indianred1 global_ec=20-gold1')
        expected_root = ('bg=#bc9700 root_bg=#ff7474 root_bc=#ebc300 '
                         'root_fg=#bc9700 root_symb=star global_bc=#ff7474 global_ec=#ebc300')
        for theme in ('default', 'nord'):
            for mode in ('node ', 'block ', 'md noheader '):
                for root_mode in ('', 'md noheader '):
                    with self.subTest(theme=theme, mode=mode, root_mode=root_mode):
                        actual = self.render(mode + shaded, root_mode + root, theme, bool(root_mode))
                        expected = self.render(mode + literal, root_mode + expected_root, theme, bool(root_mode))
                        self.assertEqual(expected, actual)
                        result = subprocess.run(['dot', '-Tsvg'], input=actual, text=True,
                                                capture_output=True, timeout=30)
                        self.assertEqual(0, result.returncode, result.stderr)
                        self.assertNotIn('Warning:', result.stderr)

    def test_attribute_aliases_and_subgraph_title_accept_shades(self):
        for key in ('bgcolor', 'fgcolor', 'sgtitle'):
            with self.subTest(key=key):
                self.assertEqual(self.render('node sgr"Title" ' + key + '=#ebc300'),
                                 self.render('node sgr"Title" ' + key + '=20-gold1'))
        for key in ('bgcolor', 'global_edge_color'):
            with self.subTest(key=key):
                self.assertEqual(self.render('node', key + '=#ebc300'),
                                 self.render('node', key + '=20-gold1'))
