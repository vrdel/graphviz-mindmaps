import unittest
import re
import shutil
import subprocess
from types import SimpleNamespace
from unittest.mock import patch

from graphviz_mindmaps import constants, fontawesome
from graphviz_mindmaps.cli import build_parser, build_runtime
from graphviz_mindmaps.model.document import RenderSession
from graphviz_mindmaps.parser.outline import ExtractMindmapBlocks
from graphviz_mindmaps.render.dot import GenDot
from graphviz_mindmaps.render.label_html import ApplyInlineBacktickBold
from graphviz_mindmaps.theme import ApplyTheme, THEME_PALETTES


class RootThemeTests(unittest.TestCase):
    def test_output_order_defaults_to_nodesfirst_with_local_root_overrides(self):
        from xml.etree import ElementTree as ET
        runtime = build_runtime('default')
        for requested, expected in (('', 'nodesfirst'), ('outputorder=edgesfirst', 'edgesfirst'),
                                     ('outputorder=breadthfirst', 'breadthfirst'),
                                     ('outputorder="NODESFIRST"', 'nodesfirst')):
            with self.subTest(requested=requested):
                dot = self.render(runtime, root_attrs=requested).dotbuf
                self.assertIn('outputorder="' + expected + '"', dot)
                if shutil.which('dot'):
                    result = subprocess.run(['dot', '-Tsvg'], input=dot, text=True,
                                            capture_output=True, timeout=30)
                    self.assertEqual(0, result.returncode, result.stderr)
                    kinds = [element.get('class') for element in ET.fromstring(result.stdout).iter()
                             if element.get('class') in {'node', 'edge'}]
                    if expected == 'nodesfirst':
                        self.assertLess(max(i for i, kind in enumerate(kinds) if kind == 'node'),
                                        min(i for i, kind in enumerate(kinds) if kind == 'edge'))
                    elif expected == 'edgesfirst':
                        self.assertLess(max(i for i, kind in enumerate(kinds) if kind == 'edge'),
                                        min(i for i, kind in enumerate(kinds) if kind == 'node'))
        self.assertIn('outputorder="nodesfirst"', self.render(runtime).dotbuf)
        self.assertIn('outputorder="nodesfirst"',
                      self.render(runtime, child_attrs='node outputorder=edgesfirst').dotbuf)
        for value in ('invalid', '""'):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'outputorder'):
                self.render(runtime, root_attrs='outputorder=' + value)

    def test_root_png_compression_is_validated_and_passed_without_leaking(self):
        def render(root_attrs='', child_attrs='node'):
            blocks = ExtractMindmapBlocks([
                '# Root', *('\t: fname=out.png ' + root_attrs).splitlines(),
                '\t# Child', '\t\t: ' + child_attrs,
            ], ApplyInlineBacktickBold)
            session = RenderSession()
            with patch('graphviz_mindmaps.render.dot.WriteImg', return_value={
                'dotbuf': '', 'tmpdir': [], 'notitle': False, 'gvroot': '',
            }) as writer:
                GenDot(blocks[0], SimpleNamespace(dotname=None, jpgname=None), session, build_runtime('default'))
                return writer.call_args.kwargs['png_compression']
        self.assertEqual(1, render())
        for level in (0, 1, 6, 9):
            self.assertEqual(level, render('png_compression=' + str(level)))
            self.assertEqual(level, render('\n\t: png_compression=' + str(level)))
        self.assertEqual(1, render(child_attrs='node png_compression=9'))
        self.assertEqual(1, render())
        for value in ('-1', '10', '1.5', 'fast', '""'):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'png_compression'):
                render('png_compression=' + value)

    def test_full_and_short_color_names_render_identically(self):
        for theme in ('default', *THEME_PALETTES):
            runtime = build_runtime(theme)
            for canonical, alias in (('corang', 'corange'),
                                     ('clavender', 'claven'),
                                     ('cyello', 'cyellow'),
                                     ('csalmon', 'csalmo'),
                                     ('cturquoise', 'cturqu'),
                                     ('cviolet', 'cviole')):
                for suffix in ('', '10', '-10'):
                    for mode in ('', 'block ', 'verbatim ', 'md '):
                        with self.subTest(theme=theme, alias=alias, suffix=suffix, mode=mode):
                            body = '\n\t\t: Lorem ipsum'
                            expected = self.render(runtime, child_attrs=mode + canonical + suffix + body)
                            actual = self.render(runtime, child_attrs=mode + alias + suffix + body)
                            self.assertEqual(expected.dotbuf, actual.dotbuf)

    def test_extra_color_nodes_have_distinct_block_fills_in_every_theme(self):
        from graphviz_mindmaps.parser.attributes import (
            ResolveColorNodeTypeToken, ResolveVerbatimFillColorToken,
        )

        for theme in ('default', *THEME_PALETTES):
            ApplyTheme(theme)
            for token in ('cteal', 'cmint', 'clavender', 'cpeach', 'csand',
                          'ccoral', 'csalmon', 'cturquoise', 'cviolet', 'colive', 'cbeige'):
                with self.subTest(theme=theme, token=token):
                    regular = re.search(r'fillcolor="([^"]+)"', constants.nodetype[token]).group(1)
                    block = constants.vrbtcolors[token]
                    self.assertNotEqual(regular, block)
                    self.assertIn(token, constants.edgetype)
                    for delta in (-10, 10):
                        adjusted = token + str(delta)
                        self.assertEqual(adjusted, ResolveColorNodeTypeToken(adjusted, constants.nodetype))
                        for base, actual in (
                            (regular, re.search(r'fillcolor="([^"]+)"', constants.nodetype[adjusted]).group(1)),
                            (block, ResolveVerbatimFillColorToken(adjusted, constants.vrbtcolors)),
                        ):
                            expected = '#' + ''.join('%02x' % min(255, max(0, int(base[i:i + 2], 16) + delta))
                                                     for i in (1, 3, 5))
                            self.assertEqual(expected, actual)

    def test_ctrans_remains_transparent_in_every_theme_and_body_mode(self):
        self.addCleanup(ApplyTheme, 'default')
        for theme in ('default', *THEME_PALETTES):
            for mode in ('', 'block ', 'verbatim ', 'draw ', 'code python ', 'md '):
                with self.subTest(theme=theme, mode=mode):
                    runtime = build_runtime(theme)
                    session = self.render(runtime, child_attrs=mode + 'ctrans\n\t\t: sample text')
                    for directory in session.tmpdir:
                        self.addCleanup(shutil.rmtree, directory, True)
                    child = next(line for line in session.dotbuf.splitlines() if 'node101[' in line)
                    self.assertIn('fillcolor="transparent"', child)
                    self.assertEqual('transparent', constants.vrbtcolors['ctrans'])
                    if mode == '' and theme != 'default':
                        self.assertIn('fontcolor="' + THEME_PALETTES[theme]['fg'] + '"', child)

    def test_ctrans_preserves_explicit_background_text_and_border_overrides(self):
        self.addCleanup(ApplyTheme, 'default')
        for mode in ('', 'block ', 'md '):
            with self.subTest(mode=mode):
                session = self.render(build_runtime('nord'), child_attrs=
                                      mode + 'ctrans bg="#123456" fg="#abcdef" bc="#654321" bw=2\n\t\t: sample')
                child = next(line for line in session.dotbuf.splitlines() if 'node101[' in line)
                self.assertIn('fillcolor="#123456"', child)
                self.assertIn('fontcolor="#abcdef"', child)
                self.assertIn('color="#654321"', child)
                self.assertIn('penwidth="2"', child)

    def test_extra_colors_render_in_regular_block_and_markdown_nodes(self):
        for theme in ('default', 'github-light', 'nord'):
            for token in ('cteal', 'cmint', 'clavender', 'cpeach', 'csand',
                          'ccoral', 'csalmon', 'cturquoise', 'cviolet', 'colive', 'cbeige'):
                for mode in ('', 'block ', 'verbatim ', 'md '):
                    with self.subTest(theme=theme, token=token, mode=mode):
                        session = self.render(build_runtime(theme), child_attrs=mode + token + '\n\t\t: Lorem ipsum')
                        fill = (constants.vrbtcolors[token] if mode else
                                re.search(r'fillcolor="([^"]+)"', constants.nodetype[token]).group(1))
                        child = next(line for line in session.dotbuf.splitlines() if 'node101[' in line)
                        self.assertIn('fillcolor="%s"' % fill, child)

    def test_multiline_root_headings_match_semicolon_titles(self):
        titles = ['for models.Item use custom behavior', 'second line']
        attrs = ['fname=out.jpg notitle root_symb=check root_sym1gf35',
                 'l1w2fmld l1mr l2fe l2f30 l2b El1it']

        def render(headings, formatting=attrs):
            blocks = ExtractMindmapBlocks(
                ['# ' + title for title in headings] +
                ['\t: ' + attr for attr in formatting] +
                ['\t# Child', '\t\t: node'], ApplyInlineBacktickBold)
            self.assertEqual(1, len(blocks))
            session = RenderSession()
            with patch('graphviz_mindmaps.render.dot.WriteDot'):
                GenDot(blocks[0], SimpleNamespace(dotname='out.dot', jpgname=None),
                       session, build_runtime('default'))
            return session

        multiline = render(titles)
        self.assertEqual(multiline.dotbuf, render(['; '.join(titles)]).dotbuf)
        root = next(line for line in multiline.dotbuf.splitlines() if 'node1[' in line)
        self.assertIn('<B><FONT FACE="%s">models.Item</FONT></B>' % constants.font['mono'], root)
        self.assertIn('FACE="Dejavu Serif"', root)
        self.assertIn('POINT-SIZE="30"', root)
        self.assertIn('<I>', root)
        self.assertIn('COLOR="%s"' % constants.fontcolor['b'], root)
        self.assertIn('FACE="FontAwesome"', root)
        self.assertIn('POINT-SIZE="35"', root)
        self.assertLess(root.index('FACE="FontAwesome"'), root.index('BGCOLOR='))
        plain = render(titles, [attrs[0]])
        child = lambda session: next(line for line in session.dotbuf.splitlines() if 'node101[' in line)
        self.assertEqual(child(plain), child(multiline))
        if shutil.which('dot'):
            result = subprocess.run(['dot', '-Tsvg'], input=multiline.dotbuf, capture_output=True, text=True)
            self.assertEqual(0, result.returncode, result.stderr)

    def test_multiline_root_extraction_keeps_maps_and_indentation_separate(self):
        for indent in ('', '\t'):
            with self.subTest(indent=indent):
                lines = [indent + line for line in [
                    '# First', '# continued # text', '\t: fname=first.jpg',
                    '\t: l2fm', '# Second', '# final line', '\t: fname=second.jpg',
                ]]
                blocks = ExtractMindmapBlocks(lines, ApplyInlineBacktickBold)
                self.assertEqual(2, len(blocks))
                self.assertEqual(indent + '# First; continued # text', blocks[0][0])
                self.assertEqual(indent + '# Second; final line', blocks[1][0])
                self.assertEqual(indent + '\t: l2fm', blocks[0][-1])

    def test_root_word_selectors_ignore_icon_row(self):
        for selector in ('w2fm', 'l1w2fm', 'l1Ew2fm'):
            with self.subTest(selector=selector):
                blocks = ExtractMindmapBlocks([
                    '# first second third', '\t: fname=out.jpg root_symb=check ' + selector,
                ], ApplyInlineBacktickBold)
                session = RenderSession()
                with patch('graphviz_mindmaps.render.dot.WriteDot'):
                    GenDot(blocks[0], SimpleNamespace(dotname='out.dot', jpgname=None),
                           session, build_runtime('default'))
                self.assertIn('<FONT FACE="%s">second</FONT>' % constants.font['mono'], session.dotbuf)
                self.assertEqual(1, session.dotbuf.count('<FONT FACE="%s">' % constants.font['mono']))

    def test_root_symbol_color_and_size_override_only_selected_icon(self):
        for theme in ('default', 'github-light', 'nord'):
            with self.subTest(theme=theme):
                runtime = build_runtime(theme)
                attrs = 'root_symb=book:star:check root_fg=white'
                plain = self.render(runtime, attrs)
                changed = self.render(runtime, attrs + '\n\t: root_sym3rf35')
                root = next(line for line in changed.dotbuf.splitlines() if 'node1[' in line)
                self.assertIn('fontcolor="white"', root)
                self.assertIn('<FONT FACE="FontAwesome" COLOR="%s" POINT-SIZE="35">%s</FONT>'
                              % (constants.fontcolor['r'], fontawesome.symb['check']), root)
                self.assertEqual(2, root.count('COLOR="white" POINT-SIZE="25"'))
                child = lambda session: next(line for line in session.dotbuf.splitlines() if 'node101[' in line)
                self.assertEqual(child(plain), child(changed))

    def test_root_symbol_partial_and_group_controls(self):
        session = self.render(build_runtime('nord'),
                              'root_sym[1,3]gf35 root_sym2f40 root_sym2b\n\t: '
                              'root_symb=book:star:check root_fg=white')
        root = next(line for line in session.dotbuf.splitlines() if 'node1[' in line)
        self.assertEqual(2, root.count('COLOR="%s" POINT-SIZE="35"' % constants.fontcolor['g']))
        self.assertIn('COLOR="%s" POINT-SIZE="40"' % constants.fontcolor['b'], root)

    def test_child_and_out_of_range_controls_do_not_style_root_symbols(self):
        runtime = build_runtime('default')
        attrs = 'root_symb=book:star:check'
        plain = self.render(runtime, attrs)
        self.assertEqual(plain.dotbuf, self.render(runtime, attrs + ' root_sym0gf35 root_sym4gf35').dotbuf)
        changed = self.render(runtime, attrs, child_attrs='node root_sym3gf35')
        root = lambda session: next(line for line in session.dotbuf.splitlines() if 'node1[' in line)
        self.assertEqual(root(plain), root(changed))

    def test_consecutive_root_attribute_lines_match_single_line(self):
        attrs = [
            'leaf=node sgmargin=2 theme=github-light',
            'bg=#efefef root_bw=4 root_bs=dashed root_bg=seagreen1',
            'root_symb=check',
        ]
        runtime = build_runtime('default')
        single = self.render(runtime, ' '.join(attrs))
        multiple = self.render(runtime, '\n\t: ' + '\n\t: '.join(attrs))
        self.assertEqual(single.dotbuf, multiple.dotbuf)
        self.assertEqual('#efefef', multiple.bgcolor)
        self.assertIn('fillcolor="seagreen1"', multiple.dotbuf)
        self.assertIn('penwidth="4"', multiple.dotbuf)
        self.assertIn('FACE="FontAwesome"', multiple.dotbuf)

    def test_root_continuations_preserved_without_merging_child_attributes(self):
        lines = [
            '# Root', '\t: fname=out.jpg notitle',
            '\t: theme=github-light', '\t: root_symb=check',
            '\t# Child', '\t\t: node', '\t\t: bg=red root_bg=red',
            '\t# Sibling', '\t\t: node',
        ]
        blocks = ExtractMindmapBlocks(lines, ApplyInlineBacktickBold)
        self.assertEqual([lines[:6] + lines[7:]], blocks)

    def test_root_only_map_preserves_last_attribute_line(self):
        lines = ['# Root', '\t: fname=out.jpg', '\t: root_bg=seagreen1']
        self.assertEqual([lines], ExtractMindmapBlocks(lines, ApplyInlineBacktickBold))

    def test_root_borders_override_defaults_without_affecting_children(self):
        for theme in ('default', 'nord'):
            for style in ('solid', 'dashed', 'dotted', 'rounded,dashed'):
                with self.subTest(theme=theme, style=style):
                    runtime = build_runtime(theme)
                    defaults = 'global_bw=7 global_bs=dotted global_bc=red'
                    plain = self.render(runtime, defaults)
                    changed = self.render(runtime, defaults +
                                          ' root_bw=2.5 root_bs="%s" root_bc="#123456" root_bg=navy' % style)
                    root = next(line for line in changed.dotbuf.splitlines() if 'node1[' in line)
                    self.assertIn('penwidth="2.5"', root)
                    self.assertIn('style="radial,%s"' % style, root)
                    self.assertIn(' color="#123456"', root)
                    self.assertIn('fillcolor="navy"', root)
                    self.assertEqual(1, root.count('style='))
                    child = lambda session: next(line for line in session.dotbuf.splitlines() if 'node101[' in line)
                    self.assertEqual(child(plain), child(changed))
                    self.assertEqual(plain.dotbuf, self.render(runtime, defaults).dotbuf)

    def test_root_border_zero_width_and_child_attributes(self):
        runtime = build_runtime('nord')
        plain = self.render(runtime)
        root = lambda session: next(line for line in session.dotbuf.splitlines() if 'node1[' in line)
        self.assertIn('penwidth="0"', root(self.render(runtime, 'root_bw=0')))
        self.assertIn(' color="navy"', root(self.render(runtime, 'root_bc=navy')))
        child = self.render(runtime, child_attrs='node root_bw=0 root_bs=dashed root_bc=red')
        self.assertEqual(root(plain), root(child))

    def test_root_icons_resolve_names_aliases_and_use_default_symbol_color(self):
        runtime = build_runtime('nord')
        session = self.render(runtime, 'root_symb="book:quest:missing-icon:lightbulb-o"')
        root = next(line for line in session.dotbuf.splitlines() if 'node1[' in line)
        self.assertEqual(3, root.count('FACE="FontAwesome"'))
        self.assertIn('fontcolor="%s"' % THEME_PALETTES['nord']['fg'], root)
        self.assertEqual(3, root.count('COLOR="%s"' % constants.fontcolor['r']))
        previous = -1
        for name in ('book', 'question-circle', 'lightbulb-o'):
            position = root.index('>%s</FONT>' % fontawesome.symb[name])
            self.assertGreater(position, previous)
            previous = position
        self.assertIn('</FONT></TD></TR><TR><TD>Root', root)
        self.assertNotIn('FACE="FontAwesome"', self.render(runtime).dotbuf)

    def test_explicit_root_fg_overrides_title_and_icon_colors(self):
        for attrs in ('root_fg=white root_symb=book:star',
                      'root_symb=book:star root_fg="#abcdef"',
                      'root_symb=book:star\n\t: root_fg="#abcdef"'):
            with self.subTest(attrs=attrs):
                color = 'white' if 'white' in attrs else '#abcdef'
                session = self.render(build_runtime('nord'), attrs)
                root = next(line for line in session.dotbuf.splitlines() if 'node1[' in line)
                self.assertIn('fontcolor="%s"' % color, root)
                self.assertEqual(2, root.count('COLOR="%s"' % color))

    def test_unknown_or_child_root_icons_do_not_change_root(self):
        runtime = build_runtime('default')
        plain = self.render(runtime)
        self.assertEqual(plain.dotbuf, self.render(runtime, 'root_symb=missing-icon').dotbuf)
        child = self.render(runtime, child_attrs='node root_symb=book')
        root = lambda session: next(line for line in session.dotbuf.splitlines() if 'node1[' in line)
        self.assertEqual(root(plain), root(child))

    def test_subgraph_title_colors_match_regular_nodes_in_each_theme(self):
        from graphviz_mindmaps.parser.attributes import ResolveSubgraphTitleColor, ResolveVerbatimFillColorToken
        for theme in ('default', 'nord', 'github-light', 'gruvbox'):
            runtime = build_runtime(theme)
            for token in ('cred', 'cred10', 'cred-20', 'cmint10', 'cyellow-20', 'ctrans'):
                with self.subTest(theme=theme, token=token):
                    regular = self.render(runtime, child_attrs=token)
                    node = next(line for line in regular.dotbuf.splitlines() if 'node101[' in line)
                    fill = re.search(r'fillcolor="([^"]+)"', node).group(1)
                    changed = self.render(runtime, child_attrs='node sgr"Section" sgtitle=' + token)
                    self.assertIn('<TD BGCOLOR="%s" COLOR="#000000">Section</TD>' % fill, changed.dotbuf)
                    self.assertEqual(fill, ResolveSubgraphTitleColor(' ' + token + ' '))
                    if shutil.which('dot'):
                        result = subprocess.run(['dot', '-Tsvg'], input=changed.dotbuf,
                                                text=True, capture_output=True, timeout=30)
                        self.assertEqual(0, result.returncode, result.stderr)
                        self.assertNotIn('Warning:', result.stderr)
            for token in ('cwhite', 'cwhite10', 'cdef'):
                self.assertEqual(ResolveVerbatimFillColorToken(token, constants.vrbtcolors),
                                 ResolveSubgraphTitleColor(token))

    def test_root_background_color_tokens_match_regular_nodes_and_follow_theme(self):
        for theme in ('default', 'nord', 'github-light', 'gruvbox'):
            runtime = build_runtime(theme)
            plain = self.render(runtime)
            for token in ('cgreen', 'cmint10', 'cyello-20', 'cyellow-20', 'ctrans',
                          'cgreen999', 'cmint-999'):
                with self.subTest(theme=theme, token=token):
                    changed = self.render(runtime, root_attrs='root_bg=' + token, child_attrs=token)
                    root = next(line for line in changed.dotbuf.splitlines() if 'node1[' in line)
                    child = next(line for line in changed.dotbuf.splitlines() if 'node101[' in line)
                    fill = re.search(r'fillcolor="([^"]+)"', child).group(1)
                    self.assertIn('fillcolor="' + fill + '"', root)
                    self.assertEqual(plain.bgcolor, changed.bgcolor)
                    # Explicit root overrides are local to this mindmap.
                    self.assertEqual(plain.dotbuf, self.render(runtime).dotbuf)
                    if shutil.which('dot'):
                        result = subprocess.run(['dot', '-Tsvg'], input=changed.dotbuf,
                                                text=True, capture_output=True, timeout=30)
                        self.assertEqual(0, result.returncode, result.stderr)
                        self.assertNotIn('not a known color', result.stderr)
        runtime = build_runtime('default')
        overridden = self.render(runtime, 'theme=nord root_bg=cmint10', child_attrs='cmint10')
        root = next(line for line in overridden.dotbuf.splitlines() if 'node1[' in line)
        child = next(line for line in overridden.dotbuf.splitlines() if 'node101[' in line)
        self.assertEqual(re.search(r'fillcolor="([^"]+)"', root).group(1),
                         re.search(r'fillcolor="([^"]+)"', child).group(1))

    def test_block_and_markdown_bg_tokens_use_regular_node_fills(self):
        for theme in ('default', 'nord', 'github-light', 'gruvbox'):
            runtime = build_runtime(theme)
            plain = self.render(runtime)
            for token in ('cgreen10', 'cmint10', 'cyellow-20', 'ctrans'):
                regular = self.render(runtime, child_attrs=token)
                regular_node = next(line for line in regular.dotbuf.splitlines() if 'node101[' in line)
                fill = re.search(r'fillcolor="([^"]+)"', regular_node).group(1)
                for mode in ('block', 'md'):
                    for key in ('bg', 'bgcolor'):
                        with self.subTest(theme=theme, token=token, mode=mode, key=key):
                            changed = self.render(runtime, child_attrs=
                                                  mode + ' ccoral ' + key + '=' + token + '\n\t\t: Sample text')
                            child = next(line for line in changed.dotbuf.splitlines() if 'node101[' in line)
                            self.assertIn('fillcolor="' + fill + '"', child)
                            self.assertEqual(plain.bgcolor, changed.bgcolor)
                            self.assertEqual(plain.dotbuf, self.render(runtime).dotbuf)
                            if shutil.which('dot'):
                                result = subprocess.run(['dot', '-Tsvg'], input=changed.dotbuf,
                                                        text=True, capture_output=True, timeout=30)
                                self.assertEqual(0, result.returncode, result.stderr)
                                self.assertNotIn('not a known color', result.stderr)

    def test_border_color_tokens_match_regular_fills_without_changing_backgrounds(self):
        self.addCleanup(ApplyTheme, 'default')
        for theme in ('default', 'nord', 'github-light', 'gruvbox'):
            runtime = build_runtime(theme)
            plain = self.render(runtime)
            for token in ('cgreen', 'cmint10', 'cyello-20', 'cyellow-20', 'ctrans',
                          'cgreen999', 'cmint-999', 'cyan', 'navy', '#123456'):
                with self.subTest(theme=theme, token=token):
                    expected = self.render(runtime, root_attrs='root_bg=' + token)
                    expected_root = next(line for line in expected.dotbuf.splitlines() if 'node1[' in line)
                    color = re.search(r'fillcolor="([^"]+)"', expected_root).group(1)
                    changed = self.render(runtime, 'root_bc=' + token, 'node bc="' + token + '"')
                    for node in ('node1[', 'node101['):
                        before = next(line for line in plain.dotbuf.splitlines() if node in line)
                        after = next(line for line in changed.dotbuf.splitlines() if node in line)
                        self.assertEqual(color, re.search(r'\bcolor="([^"]+)"', after).group(1))
                        self.assertEqual(re.search(r'fillcolor="([^"]+)"', before).group(1),
                                         re.search(r'fillcolor="([^"]+)"', after).group(1))
                    self.assertEqual(plain.dotbuf, self.render(runtime).dotbuf)
                    if shutil.which('dot'):
                        result = subprocess.run(['dot', '-Tsvg'], input=changed.dotbuf,
                                                text=True, capture_output=True, timeout=30)
                        self.assertEqual(0, result.returncode, result.stderr)
                        self.assertNotIn('not a known color', result.stderr)
        changed = self.render(build_runtime('default'), 'theme=nord root_bc=cmint10', 'node bc=cmint10')
        root = next(line for line in changed.dotbuf.splitlines() if 'node1[' in line)
        child = next(line for line in changed.dotbuf.splitlines() if 'node101[' in line)
        self.assertEqual(re.search(r'\bcolor="([^"]+)"', root).group(1),
                         re.search(r'\bcolor="([^"]+)"', child).group(1))

    def test_root_colors_override_theme_without_changing_children_or_canvas(self):
        for theme in ('default', 'nord'):
            with self.subTest(theme=theme):
                runtime = build_runtime(theme)
                plain = self.render(runtime)
                changed = self.render(runtime, 'root_bg="#123456" root_fg="white"')
                root = next(line for line in changed.dotbuf.splitlines() if 'node1[' in line)
                self.assertIn('fillcolor="#123456"', root)
                self.assertIn('fontcolor="white"', root)
                self.assertEqual(1, root.count('fillcolor='))
                self.assertEqual(1, root.count('fontcolor='))
                self.assertEqual(plain.bgcolor, changed.bgcolor)
                child = lambda session: next(line for line in session.dotbuf.splitlines() if 'node101[' in line)
                self.assertEqual(child(plain), child(changed))
                self.assertEqual(plain.dotbuf, self.render(runtime).dotbuf)

    def test_individual_root_colors_and_child_attributes(self):
        runtime = build_runtime('nord')
        for attrs, expected in (('root_bg=navy', 'fillcolor="navy"'),
                                ('root_fg="#abcdef"', 'fontcolor="#abcdef"')):
            with self.subTest(attrs=attrs):
                session = self.render(runtime, attrs)
                root = next(line for line in session.dotbuf.splitlines() if 'node1[' in line)
                self.assertIn(expected, root)
                other = 'fontcolor' if attrs.startswith('root_bg') else 'fillcolor'
                color = THEME_PALETTES['nord']['fg' if other == 'fontcolor' else 'panel']
                self.assertIn('%s="%s"' % (other, color), root)
        plain = self.render(runtime)
        child_attrs = self.render(runtime, child_attrs='node root_bg=navy root_fg=white')
        root = lambda session: next(line for line in session.dotbuf.splitlines() if 'node1[' in line)
        self.assertEqual(root(plain), root(child_attrs))

    def test_themes_work_from_cli_and_root_and_preserve_borderless_images(self):
        for name in THEME_PALETTES:
            with self.subTest(theme=name):
                args = build_parser().parse_args(['--theme', name])
                cli_session = self.render(build_runtime(args.theme))
                root_session = self.render(build_runtime('nord'), 'theme=' + name)
                self.assertEqual(cli_session.dotbuf, root_session.dotbuf)
                self.assertEqual(THEME_PALETTES[name]['bg'], root_session.bgcolor)
                self.assertIn('shape=none', constants.nodetype['img'])
                self.assertIn('fillcolor="%s"' % THEME_PALETTES[name]['panel'], root_session.dotbuf)

    def tearDown(self):
        ApplyTheme('default')

    def render(self, runtime, root_attrs='', child_attrs='node'):
        blocks = ExtractMindmapBlocks([
            '# Root', *('\t: fname=out.jpg ' + root_attrs).splitlines(),
            '\t# Child', '\t\t: ' + child_attrs,
        ], ApplyInlineBacktickBold)
        session = RenderSession()
        with patch('graphviz_mindmaps.render.dot.WriteDot'):
            GenDot(blocks[0], SimpleNamespace(dotname='out.dot', jpgname=None), session, runtime)
        return session

    def test_root_theme_overrides_cli_and_does_not_leak_to_next_map(self):
        runtime = build_runtime('papercolor')
        nord = self.render(runtime, 'theme=nord')
        self.assertEqual(THEME_PALETTES['nord']['bg'], nord.bgcolor)
        self.assertIn('fillcolor="%s"' % THEME_PALETTES['nord']['panel'], nord.dotbuf)
        self.assertIn('fontcolor="%s"' % THEME_PALETTES['nord']['fg'], nord.dotbuf)
        paper = self.render(runtime)
        self.assertEqual(THEME_PALETTES['papercolor']['bg'], paper.bgcolor)
        self.assertIn('fillcolor="%s"' % THEME_PALETTES['papercolor']['panel'], paper.dotbuf)
        self.assertEqual('papercolor', runtime.theme_name)

    def test_explicit_default_theme_overrides_cli(self):
        session = self.render(build_runtime('nord'), 'theme=default')
        self.assertEqual(constants.DEFAULT_BGCOLOR, session.bgcolor)

    def test_explicit_colors_override_root_theme(self):
        session = self.render(build_runtime('default'), 'theme=nord bg="#123456"',
                              'node bg="#abcdef" fg="#fedcba"')
        self.assertEqual('#123456', session.bgcolor)
        self.assertIn('fillcolor="#abcdef"', session.dotbuf)
        self.assertIn('fontcolor="#fedcba"', session.dotbuf)

    def test_child_theme_does_not_select_global_palette(self):
        session = self.render(build_runtime('papercolor'), child_attrs='node theme=nord')
        self.assertEqual(THEME_PALETTES['papercolor']['bg'], session.bgcolor)

    def test_unknown_root_theme_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'unknown theme: missing'):
            self.render(build_runtime('default'), 'theme=missing')
