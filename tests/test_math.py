from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

from PIL import Image, ImageDraw

from graphviz_mindmaps.model.document import MarkdownBody
from graphviz_mindmaps.parser.markdown import ParseMarkdown
from graphviz_mindmaps.render.markdown import RenderMarkdown

ROOT = Path(__file__).resolve().parents[1]
SVG = '{http://www.w3.org/2000/svg}'
HAS_MATHJAX = bool(shutil.which('node') and shutil.which('rsvg-convert') and
                   (ROOT / 'node_modules/@mathjax/src/package.json').exists())


def body(source, locations=None):
    return MarkdownBody(source, 'example.otl', 'Equations', 4, locations=locations or [])


class MathParsingTests(unittest.TestCase):
    def test_inline_display_and_tex_contents_are_preserved(self):
        blocks = ParseMarkdown(body(r'Value $a -> b$ and $\alpha + \beta$.' + '\n\n$$\n'
                                    + r'\frac{x}{y}' + '\n$$'))
        self.assertEqual(['paragraph', 'math_block'], [b.kind for b in blocks])
        self.assertEqual(['a -> b', r'\alpha + \beta'], [r.text for r in blocks[0].runs if r.math])
        self.assertEqual(r'\frac{x}{y}', blocks[1].source.strip())
        self.assertEqual(2, blocks[1].source_line)

    def test_code_escaped_dollars_currency_and_existing_list_marker_stay_literal(self):
        source = r'Cost $5 and $10; escaped \$x\$; code `$x$`.' + '\n\n- $ existing callout\n\n```text\n$x$\n```'
        blocks = ParseMarkdown(body(source))
        self.assertFalse(any(r.math for b in blocks for r in b.runs))
        self.assertEqual('$x$', blocks[-1].source.strip())
        self.assertTrue(blocks[1].children[0].callout)
        self.assertEqual('existing callout', blocks[1].children[0].children[0].runs[0].text)

    def test_currency_suffixes_remain_literal_beside_real_equations(self):
        for currency in ('12.5 k$,\nthen 14 k$', '12 USD$, then 14 USD$', '12$, then 14$'):
            with self.subTest(currency=currency):
                source = 'Prices: ' + currency + '. Formula ($x^2$), **$y$**, and $2+2=4$.'
                runs = ParseMarkdown(body(source))[0].runs
                self.assertEqual(['x^2', 'y', '2+2=4'], [run.text for run in runs if run.math])
                self.assertIn(currency.replace('\n', ' '), ''.join(run.text for run in runs if not run.math))
        with patch('graphviz_mindmaps.render.markdown.RenderMathImage',
                   side_effect=AssertionError('currency must not invoke MathJax')) as render:
            for wrap in (True, False):
                label = RenderMarkdown(body('Prices: 12.5 k$,\nthen 14 k$ after fees.'), [], wrap=wrap)
                self.assertIn('k$', label)
            render.assert_not_called()

    def test_math_inside_emphasis_highlights_and_links_retains_context(self):
        runs = ParseMarkdown(body(r'**$x$** ==$y$== [$z$](https://example.org)'))[0].runs
        maths = [r for r in runs if r.math]
        self.assertTrue(maths[0].bold)
        self.assertTrue(maths[1].highlight)
        self.assertEqual('https://example.org', maths[2].link)

    def test_rawmarkers_preserves_tex_and_does_not_disable_math(self):
        source = body(r'$a -> b$')
        source.rawmarkers = True
        run, = ParseMarkdown(source)[0].runs
        self.assertTrue(run.math)
        self.assertEqual('a -> b', run.text)


class MathRenderingTests(unittest.TestCase):
    def test_inline_math_keeps_punctuation_adjacent_without_raster_clipping(self):
        if not shutil.which('dot'):
            self.skipTest('Graphviz required')
        with tempfile.TemporaryDirectory() as directory:
            paths = {}
            for formula, width in (('x', 80), ('x+y', 140)):
                path = Path(directory, formula + '.png')
                image = Image.new('RGBA', (width, 24), '#ff0000')
                ImageDraw.Draw(image).rectangle((width - 10, 0, width - 1, 23), fill='#0000ff')
                image.save(path)
                paths[formula] = path
            source = ('- $x$.\n- $x+y$.\n'
                      '- A substantially wider list item stretches its enclosing table.\n\n'
                      'A wider paragraph with $x$ followed immediately by punctuation: $x+y$.')
            for wrap in (True, False):
                with self.subTest(wrap=wrap), patch('graphviz_mindmaps.render.markdown.RenderMathImage',
                                                   side_effect=lambda formula, *args, **kwargs: paths[formula]):
                    label = RenderMarkdown(body(source), [directory], width=390, wrap=wrap)
                svg = ET.fromstring(self.graphviz(label))
                images = list(svg.iter(SVG + 'image'))
                for image in images:
                    path = image.attrib['{http://www.w3.org/1999/xlink}href']
                    with Image.open(path) as equation:
                        expected_width = equation.width * 72 / 96
                    self.assertAlmostEqual(expected_width,
                        float(image.attrib['width'].removesuffix('px')), delta=1)
                periods = [element for element in svg.iter(SVG + 'text') if element.text == '.']
                self.assertEqual(3, len(periods))
                for period in periods:
                    baseline = float(period.attrib['y'])
                    adjacent = [image for image in images if
                                float(image.attrib['y']) <= baseline <= float(image.attrib['y']) +
                                float(image.attrib['height'].removesuffix('px'))]
                    self.assertTrue(adjacent)
                    image = max(adjacent, key=lambda element: float(element.attrib['x']))
                    gap = float(period.attrib['x']) - (float(image.attrib['x']) +
                                                      float(image.attrib['width'].removesuffix('px')))
                    self.assertGreaterEqual(gap, -1)
                    self.assertLessEqual(gap, 2)
                output = Path(directory, 'render.png')
                result = subprocess.run(['dot', '-Tpng', '-o', str(output)],
                    input='digraph { n [shape=plain label=<' + label + '>]; }',
                    text=True, capture_output=True, timeout=30)
                self.assertEqual(0, result.returncode, result.stderr)
                self.assertNotIn('Warning:', result.stderr)
                with Image.open(output) as raster:
                    colors = raster.convert('RGB').getcolors(raster.width * raster.height)
                    blue = sum(count for count, (r, g, b) in colors if b > 200 and r < 50 and g < 50)
                    self.assertGreater(blue, 400, 'right edges of equation images were clipped')

    def graphviz(self, label):
        if not shutil.which('dot'):
            self.skipTest('Graphviz required')
        result = subprocess.run(['dot', '-Tsvg'], input='digraph { n [shape=plain label=<' + label + '>]; }',
                                capture_output=True, text=True)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertNotIn('Warning:', result.stderr)
        return result.stdout

    def test_math_errors_include_outline_location(self):
        source = body('Text\n\n$$\n\\bad\n$$', [(10+i, 3) for i in range(5)])
        with patch('graphviz_mindmaps.render.markdown.RenderMathImage', side_effect=ValueError('invalid TeX')):
            with self.assertRaisesRegex(ValueError, r'example.otl:12: Markdown node.*invalid TeX'):
                RenderMarkdown(source, [])
            source = body(r'$\bad$', [(21, 3)])
            with self.assertRaisesRegex(ValueError, r'example.otl:21: Markdown node.*invalid TeX'):
                RenderMarkdown(source, [])

    def test_plain_markdown_does_not_invoke_mathjax(self):
        with patch('graphviz_mindmaps.render.markdown.RenderMathImage', side_effect=AssertionError('unexpected math rendering')) as render:
            RenderMarkdown(body(r'Cost $5 or $10 and `$x$`.'), [])
            render.assert_not_called()

    @unittest.skipUnless(HAS_MATHJAX, 'MathJax, Node and librsvg required')
    def test_real_inline_and_display_math_in_nested_markdown_and_wrapping(self):
        inline = r'Energy $E=mc^2$ and a fraction $\frac{a}{b}$ in text.'
        nested = ('## Heading $x^2$\n\n' + inline + '\n\n==Math $a+b$==\n\n' +
                  r'- Item $\alpha+\beta$' + '\n\n> Quote $x+y$\n\n::: info Equation\n' + inline + '\n:::\n\n' +
                  '| Symbol | Value |\n| --- | --- |\n| $x$ | $y$ |\n\n$$\n' +
                  r'\begin{bmatrix}a & b \\ c & d\end{bmatrix}' + '\n$$')
        with tempfile.TemporaryDirectory() as directory:
            label = RenderMarkdown(body(nested), [directory], foreground='#123456', size=18, width=260)
            self.assertGreater(len(re.findall('<IMG SRC=', label)), 8)
            self.graphviz(label)
            text = 'Words before $x+y=2$ and many more words after the equation to wrap.'
            wrapped = RenderMarkdown(body(text), [directory], width=100, wrap=True)
            natural = RenderMarkdown(body(text), [directory], width=100, wrap=False)
            self.graphviz(wrapped)
            self.graphviz(natural)
            self.assertGreater(wrapped.count('<TR>'), natural.count('<TR>'))
            # Oversized display equations follow md_wrap; unwrapped ones keep
            # natural dimensions and can expand their node.
            long = body('$$' + '+'.join('x' for _ in range(30)) + '$$')
            labels = [RenderMarkdown(long, [directory], width=100, wrap=wrap) for wrap in (True, False)]
            paths = [re.search(r'<IMG SRC="([^"]+)"', label).group(1) for label in labels]
            self.assertNotEqual(paths[0], paths[1])
            with Image.open(paths[0]) as image:
                self.assertLessEqual(image.width, 134)
            self.graphviz(labels[0])
            self.graphviz(labels[1])
