from contextlib import redirect_stdout, redirect_stderr
import io
import os
from pathlib import Path
import tempfile
import unittest

from graphviz_mindmaps.commands.create_montage import main


class CreateMontageTests(unittest.TestCase):
    def test_output_named_yaml_copies_packaged_montage_sample(self):
        template = Path(__file__).resolve().parents[1] / 'templates/Montage/montage.yml'
        previous = Path.cwd()
        with tempfile.TemporaryDirectory() as directory:
            try:
                os.chdir(directory)
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(0, main(['-o', 'Example.jpg']))
                self.assertEqual(template.read_bytes(), Path('Example.yml').read_bytes())
                recipes = Path('Example.just').read_text()
                self.assertIn('montage_file := "Example.yml"', recipes)
                self.assertIn('montage_output := "Example.jpg"', recipes)
                self.assertIn('montage: (build montage_file)', recipes)
                Path('Example.just').write_text('existing recipes\n')
                Path('Example.yml').unlink()
                with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    main(['-o', 'Example.jpg'])
                self.assertFalse(Path('Example.yml').exists())
                self.assertEqual('existing recipes\n', Path('Example.just').read_text())
            finally:
                os.chdir(previous)
