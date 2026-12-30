"""Build the standalone Linux distribution of gvmm-exe.py."""
from pathlib import Path
import shutil
import subprocess

from PyInstaller.utils.hooks import collect_submodules


root = Path(SPECPATH)
node = shutil.which("node")
if not node or int(subprocess.check_output([node, "--version"], text=True).split(".")[0][1:]) < 20:
    raise SystemExit("Node.js 20 or newer is required to build the bundle")

node_modules = root / "node_modules"
for package in ("pele", "roughjs", "@mathjax/src"):
    if not (node_modules / package / "package.json").is_file():
        raise SystemExit("Run npm ci before building the bundle")

package = root / "graphviz_mindmaps"
datas = [
    (str(node_modules), "node_modules"),
    (str(package / "render" / "*.mjs"), "graphviz_mindmaps/render"),
    (str(package / "assets" / "fontawesome"), "graphviz_mindmaps/assets/fontawesome"),
    (str(root / "LICENSE"), "."),
]
for directory in ("Single", "Montage"):
    for name in ("mindmap-01.otl", "montage.yml", "justfile", "Template.wiki"):
        template = root / "templates" / directory / name
        if template.is_file():
            datas.append((str(template), f"templates/{directory}"))

# These renderers fingerprint their source files for cache invalidation.
for source in (
    "render/image_transform.py", "render/mermaid_sketch.py", "render/montage_plan.py",
    "tools/montage.py", "tools/montage_title.py",
):
    datas.append((str(package / source), f"graphviz_mindmaps/{Path(source).parent}"))

a = Analysis(
    [str(root / "gvmm-exe.py")],
    pathex=[str(root)],
    binaries=[(node, "bin")],
    datas=datas,
    hiddenimports=collect_submodules("pygments.lexers") + collect_submodules("pygments.styles"),
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="gvmm-exe.py", console=True, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name="gvmm", upx=False)
