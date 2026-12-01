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
| end `\/` | Code suffix |
| end \\/ | Escaped suffix |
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

    def test_combined_left_and_up_continuations(self):
        source = r'''| a | b | c | d |
|---|---|---|---|
| \/ | e | > | f |
| \/ | \/ | > | g |
| h | > | > | > |
'''
        table, = self.parse(source)
        header = table.children[0].children[0].children
        rows = table.children[1].children
        self.assertEqual(3, header[0].rowspan)
        self.assertEqual((2, 2), (rows[0].children[0].rowspan, rows[0].children[0].colspan))
        self.assertEqual(4, rows[-1].children[0].colspan)
        self.assertEqual([2, 1, 1], [len(row.children) for row in rows])
        for root in (False, True):
            for wrap in ('on', 'off'):
                with self.subTest(root=root, wrap=wrap):
                    dot = self.render(source, root, wrap)
                    self.assertIn('ROWSPAN="3"', dot)
                    self.assertIn('ROWSPAN="2" COLSPAN="2"', dot)
                    self.assertIn('COLSPAN="4"', dot)

    def test_horizontal_chains_in_headers_and_independent_tables(self):
        source = '| A | > | B |\n|---|---|---|\n| One | > | Two |'
        table, = self.parse(source)
        self.assertEqual(2, table.children[0].children[0].children[0].colspan)
        self.assertEqual(2, table.children[1].children[0].children[0].colspan)
        self.assertEqual(4, self.render(source + '\n\n' + source).count('COLSPAN="2"'))

    def test_invalid_merge_shapes_and_missing_neighbors_report_source_errors(self):
        for source in ('| \\/ | B |\n|---|---|\n| A | Normal |',
                       '| Missing \\/ | B |\n|---|---|\n| A | Normal |',
                       '| > | B |\n|---|---|\n| A | Normal |',
                       '| A | B |\n|---|---|\n| > | Invalid |',
                       '| A | B |\n|---|---|\n| First | > |\n| \\/ | Invalid |'):
            with self.subTest(source=source), self.assertRaisesRegex(ValueError, r'example.otl:\d+: Markdown node.*(needs a cell|rectangle)'):
                self.parse(source)

    def test_trailing_markers_append_formatted_content_to_the_cell_above(self):
        source = r'''| Marker | Purpose |
|---|---|
| `initialized` | Initialization completed; |
| \/ | skip `worker init` on later starts. \/ |
| `demo-loaded` | Demo synchronization **succeeded**; |
| \/ | consult the [guide](https://example.org) on later starts. \/ |
| `ready` | Startup completed. |
'''
        for preserve in (False, True):
            table, = self.parse(source, preserve_newlines=preserve)
            rows = table.children[-1].children
            self.assertEqual(3, len(rows))
            first = rows[0].children[1].runs
            second = rows[1].children[1].runs
            self.assertTrue(any(run.code and run.text == 'worker init' for run in first))
            self.assertTrue(any(run.link == 'https://example.org' for run in second))
            self.assertTrue(any(run.bold and run.text == 'succeeded' for run in second))
            self.assertEqual(int(preserve), sum(run.hardbreak for run in first))
            self.assertNotIn('\\/', ''.join(run.text for run in first + second))
        for root in (False, True):
            for wrap in ('on', 'off'):
                with self.subTest(root=root, wrap=wrap):
                    dot = self.render(source, root, wrap)
                    self.assertIn('worker&#160;init', dot)
                    self.assertIn('consult', dot)
                    self.assertIn('<B>succeeded</B>', dot)

    def test_repeated_text_continuations_append_in_source_order(self):
        source = r'''| Group | Details | Count |
|---|---|---|
| One | First | 1 |
| \/ | Second \/ | 2 |
| \/ | Third \/ | 3 |
'''
        table, = self.parse(source, preserve_newlines=True)
        rows = table.children[-1].children
        self.assertEqual([3, 1, 1], [len(row.children) for row in rows])
        details = rows[0].children[1]
        self.assertEqual(3, details.rowspan)
        self.assertEqual(['First', '', 'Second', '', 'Third'], [run.text for run in details.runs])
        self.render(source)
