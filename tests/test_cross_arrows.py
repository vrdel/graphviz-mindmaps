import shutil
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from graphviz_mindmaps.cli import build_runtime
from graphviz_mindmaps.model.document import RenderSession
from graphviz_mindmaps.parser.outline import ExtractMindmapBlocks
from graphviz_mindmaps.render.dot import GenDot
from graphviz_mindmaps.render.label_html import ApplyInlineBacktickBold
from graphviz_mindmaps.theme import ApplyTheme


class CrossArrowTests(unittest.TestCase):
    def test_cross_arrows_use_external_labels_and_node_endpoints(self):
        self.addCleanup(ApplyTheme, 'default')
        for number in (1, 9):
            for root_attrs in ('', 'subgraph=0'):
                for suffix, label in (('', ''), ('rt5', "'Example;connection'")):
                    with self.subTest(number=number, root_attrs=root_attrs, suffix=suffix):
                        blocks = ExtractMindmapBlocks([
                            '# Root', '\t: fname=out.jpg ' + root_attrs,
                            '\t# Source', '\t\t: node arr%d%sstart%s' % (number, suffix, label),
                            '\t# Target', '\t\t: node arr%dend' % number,
                        ], ApplyInlineBacktickBold)
                        session = RenderSession()
                        with patch('graphviz_mindmaps.render.dot.WriteDot'):
                            GenDot(blocks[0], SimpleNamespace(dotname='out.dot', jpgname=None),
                                   session, build_runtime('default'))
                        edge = next(line for line in session.dotbuf.splitlines()
                                    if line.startswith('node101 -> node102 '))
                        for attribute in ('ltail', 'lhead', 'minlen', 'maxlen', 'label'):
                            self.assertNotRegex(edge, r'\b' + attribute + '=')
                        for attribute in ('dir="forward"', 'arrowhead="vee"', 'style="dashed"',
                                          'constraint="false"', 'penwidth="%d"' % (5 if suffix else 3)):
                            self.assertIn(attribute, edge)
                        if label:
                            self.assertRegex(edge, r'xlabel=<<FONT COLOR="[^"]+">Example<BR/>connection</FONT>>')
                        else:
                            self.assertNotIn('xlabel=', edge)
                        if shutil.which('dot'):
                            result = subprocess.run(['dot', '-Tsvg'], input=session.dotbuf, text=True,
                                                    capture_output=True, timeout=30)
                            self.assertEqual(0, result.returncode, result.stderr)
                            self.assertNotIn('Warning:', result.stderr)
                            if label:
                                self.assertIn('Example', result.stdout)
                                self.assertIn('connection', result.stdout)
