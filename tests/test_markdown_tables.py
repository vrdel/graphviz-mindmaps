import shutil
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from graphviz_mindmaps.cli import build_runtime
from graphviz_mindmaps.model.document import MarkdownBody, RenderSession
from graphviz_mindmaps.parser.markdown import ParseMarkdown
from graphviz_mindmaps.parser.outline import ExtractMindmapBlocks
from graphviz_mindmaps.render.dot import GenDot
from graphviz_mindmaps.render.label_html import ApplyInlineBacktickBold
from graphviz_mindmaps.theme import ApplyTheme


EXAMPLE = r'''| Marker | Purpose |
|---|---|
| `initialized` | Initialization completed; |
| \/ | skip initialization on subsequent starts. |
| `demo-loaded` | Demo synchronization succeeded; |
| \/ | skip synchronization on subsequent starts. |
| `ready` | Startup completed. |
'''


class MarkdownTableTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(ApplyTheme, 'default')

    def parse(self, source, preserve_newlines=False):
        return ParseMarkdown(MarkdownBody(source, 'example.otl', 'Table', 10,
                                         locations=[(10 + index, 0) for index in range(len(source.splitlines()))]),
                             preserve_newlines=preserve_newlines)

    def render(self, source, root=False, wrap='off'):
        attrs = 'md noheader md_wrap=' + wrap
        lines = (['# Table', '\t: fname=out.jpg ' + attrs] +
                 ['\t: ' + line for line in source.splitlines()] if root else
                 ['# Root', '\t: fname=out.jpg', '\t# Table', '\t\t: ' + attrs] +
                 ['\t\t: ' + line for line in source.splitlines()])
        block, = ExtractMindmapBlocks(lines, ApplyInlineBacktickBold)
        session = RenderSession(tmpdir=[self.temp.name])
        with patch('graphviz_mindmaps.render.dot.WriteDot'):
            GenDot(block, SimpleNamespace(dotname='out.dot', jpgname=None), session, build_runtime('default'))
        if shutil.which('dot'):
            result = subprocess.run(['dot', '-Tsvg'], input=session.dotbuf, text=True,
                                    capture_output=True, timeout=30)
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertNotIn('Warning:', result.stderr)
        return session.dotbuf

    def test_pipe_continuations_merge_only_the_marked_column(self):
        table, = self.parse(EXAMPLE)
        rows = table.children[-1].children
        self.assertEqual([2, 1, 2, 1, 2], [len(row.children) for row in rows])
        self.assertEqual([2, 2, 1], [rows[index].children[0].rowspan for index in (0, 2, 4)])
        self.assertTrue(rows[0].children[0].runs[0].code)
        for root in (False, True):
            for wrap in ('on', 'off'):
                with self.subTest(root=root, wrap=wrap):
                    dot = self.render(EXAMPLE, root, wrap)
                    self.assertEqual(2, dot.count('ROWSPAN="2"'))
                    self.assertIn('demo-loaded', dot)
                    self.assertNotIn('>\\/<', dot)

    def test_chained_markers_and_independent_columns(self):
        source = r'''| A | B | C |
|---|:---:|---:|
| **First** | Second | One |
| \/ | \/ | Two |
| \/ | Third | Three |
'''
        table, = self.parse(source)
        rows = table.children[-1].children
        self.assertEqual(3, rows[0].children[0].rowspan)
        self.assertEqual(2, rows[0].children[1].rowspan)
        self.assertEqual([3, 1, 2], [len(row.children) for row in rows])
        dot = self.render(source)
        self.assertIn('ALIGN="CENTER" ROWSPAN="2"', dot)
        self.assertIn('<B>First</B>', dot)

    def test_code_escaped_markers_and_prose_remain_literal(self):
        source = r'''| A | B |
|---|---|
| `\/` | Code |
| \\/ | Escaped |
| before \/ after | Prose |
| ^^ | Ordinary |
| `>` | Code |
| \> | Escaped |
| &gt; | Entity |
'''
        table, = self.parse(source)
        rows = table.children[-1].children
        self.assertTrue(all(len(row.children) == 2 for row in rows))
        self.assertTrue(all(cell.rowspan == 1 for row in rows for cell in row.children))
        self.render(source)

    def test_fully_continued_rows_do_not_emit_empty_graphviz_rows(self):
        source = r'''| A | B |
|---|---|
| First | Second |
| \/ | \/ |
| \/ | Third |
'''
        table, = self.parse(source)
        self.assertEqual(2, len(table.children[-1].children))
        self.assertEqual(2, table.children[-1].children[0].children[0].rowspan)
        self.render(source)

    def test_tables_nested_in_quotes_lists_and_containers(self):
        for source in ('> ' + EXAMPLE.replace('\n', '\n> '),
                       '* item\n\n  ' + EXAMPLE.replace('\n', '\n  '),
                       '::: note Table\n' + EXAMPLE + '\n:::'):
            with self.subTest(source=source):
                self.assertEqual(2, self.render(source).count('ROWSPAN="2"'))




    def test_upward_marker_without_a_neighbor_reports_source_error(self):
        source = r"| \/ | B |" + "\n|---|---|\n| A | Normal |"
        with self.assertRaisesRegex(ValueError, r'example.otl:10: Markdown node.*cell above'):
            self.parse(source)
