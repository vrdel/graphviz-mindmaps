"""Create a montage specification and its just recipes."""
import argparse
import json
from pathlib import Path

from graphviz_mindmaps.commands.create_mm import DEFAULT_MONTAGE, DEFAULT_OUTPUT


def main(argv=None):
    parser = argparse.ArgumentParser(prog="create-montage", description=__doc__)
    parser.add_argument("-a", "--auto", action="store_true",
                        help="explicitly request automatic naming (already implied by -o)")
    parser.add_argument("-o", "--output", type=Path, help="final montage JPEG, also used to name the .yml and .just files")
    args = parser.parse_args(argv)
    if args.auto and args.output is None:
        parser.error("--auto requires -o OUTPUT.jpg")
    output = args.output or Path(DEFAULT_OUTPUT)
    if output.suffix.lower() not in {".jpg", ".jpeg"}:
        parser.error("output must be a .jpg or .jpeg file")
    spec = output.with_suffix(".yml") if args.output is not None else output.with_name(DEFAULT_MONTAGE)
    justfile = output.with_suffix(".just") if args.output is not None else output.with_name("justfile")
    recipes = f'''export montage_file := {json.dumps(spec.name, ensure_ascii=False)}
export montage_output := {json.dumps(output.name, ensure_ascii=False)}

montage: (build montage_file)

build $target:
    @test "$target" = "$montage_file"
    gvmm-exe.py montage --cache=off "$montage_file" -o "$montage_output"

buildpreview target: (build target)
    gigaview.sh "$montage_output"
'''
    created = []
    try:
        template = Path(__file__).resolve().parents[2] / "templates" / "Montage" / DEFAULT_MONTAGE
        sample = template.read_text(encoding="utf-8")
        for path, content in ((spec, sample), (justfile, recipes)):
            with path.open("x", encoding="utf-8") as file:
                created.append(path)
                file.write(content)
    except OSError as exc:
        for path in created:
            path.unlink(missing_ok=True)
        parser.exit(1, f"create-montage: {exc}\n")
    print(f"Created {spec} and {justfile}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
