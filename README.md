# graphviz-mindmaps

Graphviz-based mindmap rendering with helper tools for image titling and montage generation.

The repo currently provides user-facing command-line tools:

- `gvmm` renders `.otl` outline files into images or `.dot` output
- `create-mm` (alias `create-mindmap`) creates mindmap project files from templates
- `copy-mm` copies a mindmap project bundle to another directory
- `move-mm` moves a mindmap project bundle to another directory
- `target-make` finds a justfile or Makefile containing an outline or YAML montage target and runs it
- `montage` builds image montages from YAML specs
- `montage-title` adds a title bar to an image

| **Single template**<br>[![Single template preview](templates/Single/mindmap-01.jpg)](templates/Single/mindmap-01.jpg) | **Markdown**<br>[![Markdown example preview](examples/markdown.jpg)](examples/markdown.jpg)<br><br>**Svgbob**<br>[![Svgbob example preview](examples/svgbob.jpg)](examples/svgbob.jpg) |
| :---: | :---: |
| [Single template source (.otl)](templates/Single/mindmap-01.otl) | [Markdown example source (.otl)](examples/markdown.otl)<br>[Svgbob example source (.otl)](examples/svgbob.otl) |

## Install

The Python package depends on:

- `Pillow`
- `Pygments`

Install with:

```bash
python3 -m pip install .
```

## Runtime Requirements

Some required tools are external executables and are not installed by `pip`.

Required:

- `dot` from Graphviz
- `gm` from GraphicsMagick

Used in some workflows:

- `just`
- `gigaview.sh`
- `gvpr` from Graphviz for `arr_route=direct` / `arr_route=auto`
- `inkscape`, used as a fallback when Graphviz's cairo bitmap renderer cannot render very large graphs directly
- Node.js 20+, the `pele` npm package, and `rsvg-convert` (Debian/Ubuntu:
  `librsvg2-bin`) for Mermaid diagrams inside Markdown nodes. Run `npm ci`
  from this repository to install the pinned Pele version. For a Python wheel
  installation, run `npm install pele@1.13.0` in the directory from which you
  invoke `gvmm`.
- Node.js 20+, `@mathjax/src`, and `rsvg-convert` for equations in Markdown
  nodes. `npm ci` installs the pinned MathJax version; wheel users can run
  `npm install @mathjax/src@4.1.3` in the directory where they invoke `gvmm`.
- Svgbob and `rsvg-convert` for ASCII diagrams. With Cargo and Rust installed,
  run `python3 tools/install_svgbob.py` to build the pinned upstream revision
  into `.tools/svgbob`. The renderer finds that local installation automatically;
  `svgbob` or `svgbob_cli` on PATH also works.

## Standalone Linux build

Build the standalone launcher in a Python environment with the project and
its build extra installed. The build uses Node.js 20 or newer and npm.

```bash
python3 -m pip install '.[standalone]'
npm ci
make standalone
dist/gvmm/gvmm-exe.py --help
```

Distribute the whole `dist/gvmm/` directory, including `_internal/`. The
launcher uses the same subcommands and flags as `gvmm-exe.py`. It includes
Python, Node.js, the JavaScript renderers (Pele, MathJax, and Rough.js), and the
project templates. No pyenv environment or npm install is needed to run it.
Build on Linux for the architecture you intend to run on.

Install the native tools and fonts listed above for the features you use.
Graphviz, GraphicsMagick, librsvg, Svgbob, and just remain system tools.
Add the bundle directory to `PATH` to invoke `gvmm-exe.py` from any project.

## Entrypoints

The wheel exposes these console scripts:

- `gvmm`
- `create-mm`
- `create-montage`
- `copy-mm`
- `move-mm`
- `target-make`
- `montage`
- `montage-title`

The repo also contains a local helper script:

- [gvmm-exe.py](/home/daniel/my_work/git.graphviz-mindmaps/graphviz-mindmaps/gvmm-exe.py)

`gvmm-exe.py` runs one of the installed tools inside a selected `pyenv` virtualenv and defaults to `graphviz-mindmap`.

For zsh completion, install the completion file from this repository:

```zsh
mkdir -p ~/.zsh/completions
cp completions/_gvmm-exe.py ~/.zsh/completions/
```

Put `fpath=(~/.zsh/completions $fpath)` in `~/.zshrc` before `compinit`.
If your setup does not already initialize completion, add `autoload -Uz compinit`
and `compinit` after the `fpath` line. In a new shell, Tab completes
`gvmm-exe.py` subcommands, options, and arguments.

## Usage

Apply a font to a selected word with `l1w2fmld` (first line, second word,
monospace, bold):

```text
# Handle example.Item with custom logic
    : commen l1w2fmld
```

Line and word numbers start at 1. Word font selectors accept `fm` (monospace),
`fa` (sans serif), `fe` (serif), and `fd` (default comic font), combined with
size and emphasis such as `l1w2fmf20ld`. Use tabs for `.otl` indentation.

In regular node titles, backticks render inline code in the same monospace font
as Markdown nodes: `` # Read `example.json` ``. Code spans preserve literal
arrows, asterisks, and HTML characters. Use `*text*` for bold text. This also
works in root titles; `fontmono` sets the font for an entire regular node.

Create template projects:

```bash
create-mm -s
create-mm -s -f justfile
create-mm -m
create-mm -m -p mindmap.otl -g montage.yml -w Notes.wiki -f justfile
create-mm -m -l 80
create-mm -m -o final-mindmap.jpg
create-mm -m --auto -o example.jpg
```

`create-mm -s` creates a single mindmap starter with `mindmap-01.otl`; pass `-f justfile` to create a build file too. `create-mm -m` creates a montage project with `montage.yml`, `justfile`, and `mindmap-01.otl`. Pass `-w Notes.wiki` to create a wiki file and include its Vimwiki HTML export step in the generated build file. Without `-w`, no wiki file is created or referenced.
Use `-o` with `-m` to change the generated justfile's final montage image name.

To assemble existing images, generate a montage YAML file and a justfile.

```bash
gvmm-exe.py create-montage -o example-montage.jpg
# Edit example-montage.yml and replace mindmap-01.jpg with your input images.
gvmm-exe.py target-make example-montage.yml
```

The `-o` option implies automatic naming (`-a` is optional). This creates `example-montage.yml` and `example-montage.just` beside the
requested output. You can also build the JPEG with
`just -f example-montage.just montage`.

For montage projects, `-a` / `--auto` derives filenames from `-o`.
`create-mm -m -a -o example.jpg` is equivalent to
`create-mm -m -o example.jpg -p example-1.otl -g example.yml -j example.just`.
Only the outline filename gets the `-1` suffix. Explicit `-p`, `-g`, `-j`, and
`-l` values control scaling. Without `-l`, its value remains 0, which keeps the
template's scale unchanged. `-j` names the justfile; `-f` remains an alias.
Auto mode requires `-m` and `-o`; wiki creation still requires `-w`.

Render one or more outline files with `gvmm`:

```bash
gvmm -f mindmap.otl
gvmm -f mindmap-1.otl mindmap-2.otl
gvmm -f mindmap.otl -i output.jpg
gvmm -f mindmap.otl -d output.dot
gvmm -f mindmap.otl -s 80
gvmm -f mindmap.otl --theme nord
gvmm -f mindmap.otl --theme gruvbox
```

For PNG output, set `png_compression=0..9` on the root attribute line:

```text
# Notes
	: fname=mindmap.png png_compression=1
	# Example
		: node
```

The default is `1` (fast compression). Use `0` for no compression, `6` for
Pillow's usual compression level, or `9` to favor smaller files over encoding
speed. All levels preserve the same pixels, dimensions, and transparency.
This setting applies to that mindmap's final PNG only; it can also appear on a
root continuation attribute line. Child nodes do not override it, and JPEG
output keeps its normal encoder settings.

After Graphviz renders, cropping, optional title framing, and optional scaling
run in memory in their existing order, followed by one final image save.
Intermediate crop/title/scale files are no longer re-encoded. Graphviz's own
initial raster output and layout algorithm are unchanged. The completed output
replaces the destination only after encoding succeeds.

Supported themes are `default`, `nord`, `papercolor`, `papercolor-dark`, `monokai`,
`gruvbox`, `solarized`, `solarized-light`, `catppuccin-latte`, `rose-pine-dawn`,
`github-light`, `one-light`, `gruvbox-light`, `dracula`, `catppuccin-mocha`,
`tokyo-night`, `one-dark`, `rose-pine`, `kanagawa`, `everforest-dark`,
`everforest-light`, `ayu-dark`, `ayu-light`, `nightfox`, and `dayfox`.

Additional light themes (adapted with lightly tinted node backgrounds):

- `solarized-light` — warm cream, based on [Solarized](https://ethanschoonover.com/solarized/).
- `catppuccin-latte` — cool light gray with colorful accents, based on [Catppuccin Latte](https://catppuccin.com/palette/).
- `rose-pine-dawn` — warm ivory with muted accents, based on [Rosé Pine Dawn](https://github.com/rose-pine/neovim/blob/main/lua/rose-pine/palette.lua).
- `github-light` — white and pale gray with clear accents, based on [GitHub Primer](https://primer.style/product/primitives/color/).
- `one-light` — near-white with colorful syntax accents, based on [Atom One Light](https://github.com/atom/one-light-syntax/blob/master/styles/colors.less).
- `gruvbox-light` — warm cream with earthy accents, based on [Gruvbox Light](https://github.com/morhetz/gruvbox).
- `everforest-light` — cream with forest accents, based on [Everforest](https://github.com/sainnhe/everforest).
- `ayu-light` — near-white with warm accents, based on [Ayu](https://github.com/ayu-theme/ayu-colors).
- `dayfox` — warm light neutrals with purple text, based on [Dayfox](https://github.com/EdenEast/nightfox.nvim).

Additional dark themes (adapted with subdued, tinted node backgrounds):

- `dracula` — charcoal with vivid accents, based on [Dracula](https://draculatheme.com/contribute).
- `catppuccin-mocha` — dark blue-gray with pastel accents, based on [Catppuccin Mocha](https://catppuccin.com/palette/).
- `tokyo-night` — deep navy with cool accents, based on [Tokyo Night](https://github.com/folke/tokyonight.nvim).
- `one-dark` — charcoal with balanced accents, based on [Atom One Dark](https://github.com/atom/one-dark-syntax/blob/master/styles/colors.less).
- `rose-pine` — deep purple with soft accents, based on [Rosé Pine](https://github.com/rose-pine/neovim/blob/main/lua/rose-pine/palette.lua).
- `kanagawa` — ink-dark with warm accents, based on [Kanagawa Wave](https://github.com/rebelot/kanagawa.nvim).
- `everforest-dark` — green-gray with earthy accents, based on [Everforest](https://github.com/sainnhe/everforest).
- `ayu-dark` — deep charcoal with amber accents, based on [Ayu](https://github.com/ayu-theme/ayu-colors).
- `nightfox` — dark navy with muted accents, based on [Nightfox](https://github.com/EdenEast/nightfox.nvim).

For example: `gvmm --theme catppuccin-latte -f mindmap.otl` or `: theme=catppuccin-latte` on the root.

Choose a theme for an individual mindmap with a root `theme=` attribute:

```text
# Notes
    : fname=mindmap.jpg theme=nord
    # Themed node
        : node
```

All themes listed above work with the root attribute. The root theme overrides `--theme` for that mindmap
only. Without it, the command-line theme applies (or `default`). Explicit root
background and node color attributes still override theme colors.

Root attributes can span consecutive lines at the same indentation, starting
with the `fname=` line:

```text
# root_node
    : fname=mindmap.jpg notitle
    : leaf=node sgmargin=2 theme=github-light
    : bg=#efefef root_bw=4 root_bs=dashed root_bg=seagreen1
    : root_symb=check
```

Use tabs for indentation in `.otl` files. This continuation syntax applies only
to the root; ordinary child attributes remain on their existing attribute line.

Set `sgtitle=` on a node to color its DOT subgraph title background. Use a palette
token (`cred`, `cblue-10`), an explicit `#RRGGBB` color, or a Graphviz color name.
Palette tokens use the active theme's **regular-node fill colors**, including
aliases and the usual shade offsets. For example, `sgtitle=cred10` matches a
regular `cred10` node. Existing block-only tokens such as `cwhite` remain accepted.

```text
# Notes
	: fname=mindmap.jpg
	# Section
		: sgr'Section title' sgtitle=cblue-10
		# Item
```

The existing `sgr'Section title'` syntax supplies the title and subgraph
background; `sgtitle` changes only the background behind the title. Title text
color, subgraph fills, and borders remain unchanged, as do nested and sibling
titles. Without `sgtitle`, the title background remains yellow (`#E9ED5F`).
Subgraph titles are rendered without underlining.

Root titles can also span consecutive `#` lines at the same indentation.
Use the usual word and line selectors on the root attribute lines:

```text
# Handle example.Item with custom logic
# Additional details
    : fname=mindmap.jpg notitle root_symb=check
    : l1w2fmld l2f30 l2b
```

This renders `example.Item` in bold monospace and the second title line in
30-point blue text. Semicolon-separated titles still work. Selectors count
title lines and words from 1, excluding root icons, and affect only the root.
Font, size, color, emphasis, ranges, and end-relative selectors work as they
do on child labels.

Use `root_bg` for the root node's fill and `root_fg` for its text color:

```text
# Notes
    : fname=mindmap.jpg theme=nord root_bg="#334155" root_fg="white"
```

These override the theme for the root node only. Named Graphviz colors and hex
colors are supported. `root_bg` also accepts regular node color tokens such as
`root_bg=cgreen`, `root_bg=cmint10`, and `root_bg=cyello-20`, including color
aliases and `ctrans`. Tokens use the active theme's regular node fill colors;
shade offsets are applied exactly as on regular nodes. The canvas background
is controlled separately by `bg` or `bgcolor`; omitted root colors retain their
theme defaults.

Graphviz named colors also support RGB shade offsets placed **before** the
name, keeping numbered color names unambiguous. `10indianred1` adds 10 to each
RGB channel; `20-gold1` subtracts 20, and `50-gold2` subtracts 50. Channels are
clamped to 0–255; these are channel offsets, not percentages. For example:

```text
# Notes
    : fname=mindmap.jpg root_bg=10indianred1 root_bc=50-gold2
    # Markdown example
        : md noheader bg=20-gold1 bc=50-gold2 md_wrap=off
        : Example text.
```

Use these prefixes with `bg` / `bgcolor`, `fg` / `fgcolor`, `bc`, `root_bg`,
`root_fg`, `root_bc`, `sgtitle`, `global_bc`, and `global_edge_color` / `global_ec`.
On the root, `bg` / `bgcolor` controls the canvas. Plain named colors and hex
values keep their existing behavior. Base RGB values come from the installed
Graphviz renderer and are cached within the process. Theme tokens keep their
existing suffix syntax, such as `cgreen10` and `cyello-20`.

On block and Markdown nodes, `bg=` (alias `bgcolor=`) also accepts theme color
tokens such as `bg=cgreen10`, `bg=cmint10`, and `bg=cyello-20`. These use the
active theme's **regular node** fill palette, including aliases and `ctrans`,
and override any bare fill token on the same node. For example,
`: md cwhite bg=cgreen10` uses the regular `cgreen` fill with a +10 RGB offset.
A bare token such as `: md cgreen10` continues to use the block/Markdown palette.

Use `root_bw` for the root border width, `root_bs` for its style (such as
`solid`, `dashed`, or `dotted`), and `root_bc` for its color:

```text
# Notes
    : fname=mindmap.jpg root_bw=3 root_bs=dashed root_bc="#88c0d0"
```

These affect only the root node and override its border settings. The border
style preserves the root fill; `root_bw=0` hides the border. Omitted attributes
keep the existing defaults.

Both `root_bc` and the regular node border attribute `bc` accept the same theme
color tokens as `root_bg`, including aliases, shade offsets, and `ctrans`.
For example, use `root_bc=cmint10` on the root and `bc=cyello-20` on a child.
These use the active theme's regular node fill colors. Named Graphviz colors
and hex colors remain supported.

Add Font Awesome icons above the root title with `root_symb`:

```text
# Notes
    : fname=mindmap.jpg root_symb=book:lightbulb-o root_bg="#334155" root_fg="white"
```

Use the same icon names as `symb=`, separated by colons. Icons use the same
default symbol color as `symb=` (the current theme's red) unless `root_fg` is
explicitly set, in which case it colors both the title and icons. Unknown icon
names are ignored.

Style individual root icons with `root_sym3rf35`: `3` selects the third
resolved icon (counting from 1), `r` selects the theme's red, and `f35` sets its
size to 35 points. Use `root_sym1g` for color only, `root_sym1f40` for size only,
or `root_sym[1,3]gf35` to style several icons. Color codes match child symbols:
`r`, `g`, `b`, `y`, `c`, `p`, `k`, and `t`.

```text
# Notes
    : fname=mindmap.jpg root_symb=book:star:check
    : root_sym3rf35
```

These controls apply only on the root. An icon's explicit color overrides
`root_fg` without changing the title; other icons retain their default color
and 25-point size. Out-of-range indices are ignored.

Set a default style for untyped leaf nodes from the root attribute line:

```text
# Notes
    : fname=mindmap.jpg notitle leaf=node
    # parent
        :
        # leaf rendered as node
            :
```

If `leaf=` is omitted, untyped leaf nodes keep the default underline style. Explicit node attributes still win, so `: todo`, `: quest`, `: cgreen`, and similar typed nodes are unchanged.

Control the layout weight of a node's incoming DOT edge with `edge_weight=5`
(short alias `edgw=5`). Set `global_edge_weight` on the root to choose the
map-wide default; an individual edge setting overrides it:

```text
# Notes
	: fname=mindmap.jpg global_edge_weight=1
	# Main branch
		: node edgw=10
	# Flexible branch
		: cblue edge_weight=0
```

Weights must be nonnegative integers, including `0`. Without these attributes,
Graphviz keeps its default weight of `1`. Higher weights encourage shorter,
straighter edges in the DOT layout; exact positioning depends on the graph's
other constraints. Weight controls layout influence, while `edgt3` controls
line thickness. A weight setting preserves the edge's existing color, style,
and arrow settings and applies only to that node's incoming edge, not its
children's edges. See [Graphviz's weight documentation](https://graphviz.org/docs/attrs/weight/).

Connect nodes with matching cross-arrow markers such as `arr1start'Example'`
and `arr1end` (use different numbers for independent arrows). Cross-arrows
connect the nodes directly, without cluster endpoints or explicit length
attributes. Their captions use DOT `xlabel` rather than `label`.

The default `outputorder=nodesfirst` draws all nodes before edges, so arrows
remain visible above node backgrounds and text. This affects all edges.
Override it on the root with `outputorder=edgesfirst` to put edges underneath
nodes, or `outputorder=breadthfirst` for Graphviz's mixed drawing order.

Control cross-arrow routing with `arr_route=routed|direct|auto`. On the root,
it sets the map-wide default; on a node, it affects arrows starting there.
Use `arr1_route=direct` for an individual arrow (replace `1` with its number).
The numbered setting wins over the node setting, which wins over the root.
The default is `routed`, preserving the existing Graphviz behavior.

Set line style separately with `arr_style=solid|dashed|dotted`. On the root,
it sets the map-wide default; on a node, it affects arrows starting there.
Numbered attributes such as `arr1_style=dotted` override both. The default is
`dashed`. Styles combine with routing, colors, thickness, and captions:

```text
# Notes
    : fname=mindmap.jpg arr_style=solid
    # Source
        : node arr1gt4start'Connection' arr1_style=dotted arr1_route=direct
    # Destination
        : node arr1end
```

```text
# Notes
    : fname=mindmap.jpg arr_route=auto
    # Source
        : node arr1start'Connection' arr1_route=direct
    # Destination
        : node arr1end
```

`direct` draws a straight line between node boundaries, even across intervening
nodes. `auto` uses straight lines when other visible nodes' bounding boxes
(with a 2-point clearance) do not obstruct the connection; otherwise it retains
the routed path. Cluster boundaries and other edges are not obstacles in this
check. Self-arrows retain their loop geometry. Captions are repositioned beside
straightened arrows.

Direct/auto routing runs after the DOT layout: node positions, cluster bounds,
and normal tree-edge paths are preserved. It requires Graphviz's `gvpr` tool
and `nop2` layout engine. `-d` exports positioned DOT using `layout=nop2`, so
rendering that file with `dot` also preserves the selected paths. Normal routed
maps retain the existing rendering path without additional Graphviz passes.

Horizontal rules created by `---` have 4 points of extra space above and below
by default. Set `hr_spacing` on a root attribute line to change this for all nodes:

```text
# Notes
    : fname=mindmap.jpg hr_spacing=4
    # before; ---; after
        : node
```

Use a nonnegative integer; `hr_spacing=0` removes the extra spacing. The setting
also applies to rules in block nodes and does not affect line-selector numbering.

Set `hr_style=solid`, `hr_style=dashed`, or `hr_style=dotted` on the root to
choose the ruler style (default: `dashed`). For example:

```text
# Notes
    : fname=mindmap.jpg hr_style=dashed hr_spacing=2
    # before; ---; after
        : node
```

Override the root ruler style for an individual node with `hr_style=`:

```text
# Notes
    : fname=mindmap.jpg hr_style=dashed
    # before; ---; after
        : node hr_style=solid
    # Block with dotted ruler
        : block hr_style=dotted
        : before
        : ---
        : after
```

Node overrides accept `solid`, `dashed`, and `dotted`. They apply only to that
node; other nodes inherit the root style. Root `hr_spacing` still applies.

Block and verbatim nodes accept `symb=book` (or multiple icons such as
`symb=book:star`) on their attribute line. Icons appear above the heading and
retain their own `sym1g`/`sym1f30` color and size settings. Body formatting such
as `f16`, `l1r`, and `El1it` does not affect the icon row; header selectors such
as `hl1r` address the heading text. `noheader` hides the heading but keeps icons.

Additional color nodes provide softer alternatives to the primary colors:

| Token | Color | Regular fill (default theme) | Block fill (default theme) |
| --- | --- | --- | --- |
| `cteal` | Teal | `#a8dfd5` | `#ddf3ef` |
| `cmint` | Mint | `#c1ebcf` | `#e5f7eb` |
| `clavender` | Lavender | `#d6bdf1` | `#eee5fa` |
| `cpeach` | Peach | `#f6c5ab` | `#fce9df` |
| `csand` | Sand | `#e6d5aa` | `#f5efdf` |
| `ccoral` | Coral | `#f5aaa0` | `#fbe3df` |
| `csalmon` / `csalmo` | Salmon | `#efb5b1` | `#fae7e5` |
| `cturquoise` / `cturqu` | Turquoise | `#99dedf` | `#dcf3f3` |
| `cviolet` / `cviole` | Violet | `#c3a6e8` | `#eae0f7` |
| `colive` | Olive | `#cbd39b` | `#edf0dd` |
| `cbeige` | Beige | `#dfc9b0` | `#f3eade` |

Use `: cteal` for a regular node, `: block cteal` for a block, or
`: md cteal` for Markdown. Block, verbatim, and Markdown nodes share the
softer fills. These colors adapt to the active theme; themed block fills blend
toward the panel background. Brightness suffixes work in both palettes:
`cteal10` lightens the fill and `cteal-10` darkens it.

Full color names and their six-letter forms are interchangeable: `corange` /
`corang`, `clavender` / `claven`, and `cyellow` / `cyello`. Both forms support
brightness suffixes, for example `corange10`, `corang10`, `clavender-10`, and
`claven-10`, on regular, block, verbatim, and Markdown nodes.

Use `cdef` on a block node to select the current theme's default regular-node fill color:

```text
# Default-colored block
    : block cdef
    : block body
```

Use `ctrans` for a transparent node background. It works on regular, block,
verbatim, draw, code, and Markdown nodes and stays transparent in every theme:

```text
# Transparent examples
\t: fname=mindmap.jpg
\t# Transparent block
\t\t: block ctrans
\t\t:
\t\t: This body shows the background behind the node.
\t# Transparent Markdown
\t\t: md ctrans noheader
\t\t: **Markdown** with a transparent background.
```

Text and borders retain their usual styling. An explicit `bg=`/`bgcolor=` value
overrides `ctrans` if both are supplied.

`block`, `verbatim`, and `draw` bodies can contain literal `# ` text, including
lines such as `: # Sample heading`. Only an outline heading without a body
prefix starts a new node.

For `block`, `verbatim`, and `draw` bodies, line selectors count from the first
nonblank body line. Internal blank lines count; surrounding blank lines and
the node header do not. This applies to both `lN` and end-relative `ElN`
selectors, including ranges such as `l[11-13]r`.
Line-specific font sizes override the body default regardless of attribute
order: `block f16 l[1,5,10]f10fm` renders those three body lines at 10 points
in monospace and the other lines at 16 points.

Code blocks can be highlighted and rendered as image-backed Graphviz nodes:

Code images have transparent backgrounds so the node background shows through.
Syntax colors and highlighted lines retain their selected code style.

Add `noheader` to a code directive to hide the node title while retaining the
code image and any explicit icons:

```text
# Python snippet
    : code python noheader l1
    : print("hello")
```

Code body lines can contain `# ` comments, including indented and inline comments.
Keep the body prefix, for example `:     # Comment`, so the line stays inside
the code node.

Set `code_theme` on the root to choose the default Pygments style for every code
node in that mindmap. A code node's `style=` overrides it, including
`style=default`. This setting is independent of the mindmap's `theme=` palette.

```text
# Notes
    : fname=mindmap.jpg theme=nord code_theme=monokai
    # Inherits monokai
        : code python
        : print("hello")
    # Uses its own style
        : code python style=friendly
        : print("world")
```

`code_theme` accepts Pygments style names. If omitted, the style is `default`;
unrecognized names fall back to `default`, just like node-level `style=`.
The setting applies only to the current mindmap.

Set a style directly on an individual code node:

```text
# Python snippet
    : code python style=monokai
    :
    : def hello(name):
    :     return f"hello {name}"
```

Add `l1`, `l12`, or an inclusive range such as `l[2-5]` to the code directive
to highlight those lines with the Pygments style's highlight color:

```text
# Python snippet
    : code python style=monokai l1 l[3-4]
    : def hello(name):
    :     greeting = f"hello {name}"
    :     print(greeting)
    :     return greeting
```

Line numbers start at the first nonblank code line, excluding the node title,
directive, and surrounding blank lines. Internal blank lines count.
Use `El1` for the last nonblank code line or `El[1-5]` for the last five lines.
Multiple selectors are combined; `l[1,3-5,12]` also works.
Line numbers beyond the code body have no effect.

Append `r`, `g`, or `b` for pale red, green, or blue highlights:
`: code python l1r l2g l3b`. Colors match the saturation and brightness of
Pygments' default yellow highlight. Ranges and end-relative selectors also
accept colors, for example `l[2-5]g` and `El1b`. If selectors overlap, the last
one wins. Selectors without a color keep the selected Pygments style's highlight color.

Find and run a generated build target:

```bash
target-make mindmap-01.otl
target-make montage.yml
target-make mindmap-01.otl p
```

For justfile projects generated by `create-mm`, `target-make mindmap-01.otl` runs `just -f justfile build mindmap-01.otl`; `target-make montage.yml` runs `just -f justfile build montage.yml`. Add the optional `p` argument to invoke the `buildpreview` recipe instead, for example `just -f justfile buildpreview mindmap-01.otl`. For Makefiles, the same argument selects a target prefixed with `preview-`; `target-make mindmap-01.otl p` runs `make -f Makefile... preview-mindmap-01.otl`.

Copy or move a whole mindmap project bundle:

```bash
copy-mm justfile archive/
copy-mm mindmap-01.otl archive/
copy-mm montage.yml archive/

move-mm justfile archive/
move-mm mindmap-01.otl archive/
move-mm montage.yml archive/
```

When the source is a justfile, `copy-mm` and `move-mm` include referenced `.otl`, `.yml/.yaml`, wiki, output, and image files. When the source is an individual `.otl` or montage YAML file, the tools first look for a related `justfile`, `Justfile`, or `*.just` in the same directory and then move the same complete bundle. If no related justfile exists, `.otl` sources include their `fname=` output and `img=` attachments; montage YAML sources include referenced images and sibling `.otl` files where present.

Node color attributes such as `cyello` are preserved when images are attached,
regardless of attribute order. They color the node behind its title and around
its images. Opaque image pixels cover that background; use a transform color
suffix such as `img_neg_sk_cyello20=photo.png` to tint the image itself.

Image nodes and attached images support temporary transforms with `img_neg=`, `img_neg_cn=`, `img_gr=`, `img_neg_gr=`, and `img_neg_gr_cn=`. Add the final `sk` stage for a grayscale contour sketch, for example `img_sk=`, `img_neg_sk=`, or `img_neg_gr_cn_sk=`. `cn` applies automatic contrast after the preceding transforms. A final theme color adds an overlay after the other effects. The optional numeric suffix sets its opacity percentage, so `img_sk_cgreen10:photo.png` blends the theme's green into the image at 10%; without a suffix, the overlay defaults to 20%. The supported colors are `cdef`, `cgreen`, `ccyan`, `cblue`, `cpink`, `cred`, `cyello`, `corang`, and `cwhite`. Append `|percent` to proportionally scale either a plain or transformed image, for example `img=photo.png|70` or `img_neg_gr_cn_sk:photo.png|20`. This works for attached images and image-only nodes; `70` means 70% of the original width and height. The original image is preserved.

Repeat an image attribute on consecutive lines to add multiple images to one node. Images are placed next to each other in one row, in source order, and the node text spans the full image row:

```text
# Example node
    : img_neg_sk_cred40=first.png|65
    : img_neg_sk_cred40=second.png|65
```

Run the same tools through the local `pyenv` helper:

```bash
./gvmm-exe.py gvmm -f mindmap.otl
./gvmm-exe.py create-mm -m
./gvmm-exe.py copy-mm montage.yml archive/
./gvmm-exe.py move-mm mindmap.otl archive/
./gvmm-exe.py target-make mindmap.otl
./gvmm-exe.py montage -o output.jpg montage.yml
./gvmm-exe.py montage-title -s s -t "Title" image.jpg
```

Browse bundled Font Awesome icon names and codes:

```bash
python3 tools/build_fontawesome_catalog.py
```

Open [fontawesome-codes.html](fontawesome-codes.html) to view the rendered icon catalog. The package ships `graphviz_mindmaps/assets/fontawesome/FontAwesome.otf`.

## Notes

- `gvmm` can read outline input from files via `-f` or from standard input.
- `montage` reads YAML montage specs. Use `submontage` for nested montage entries.
- `montage-title` is intended to title raw images; the current montage flow titles raw intermediate outputs before writing the final destination.

## Markdown nodes

Text emoticons render as emoji in node headings, regular labels, block bodies,
and Markdown text. Supported forms include:

| Expression | Emoticons | Emoji |
| --- | --- | --- |
| Smile / neutral / sad | `:-)` `:)` / `:-\|` `:\|` / `:-(` `:(` | 🙂 😐 🙁 |
| Wink | `;-)` `;)` | 😉 |
| Grin / laugh | `:-D` `:D` / `XD` `xD` `X-D` `x-D` | 😃 😆 |
| Tongue / playful wink | `:-P` `:P` / `;-P` `;P` | 😛 😜 |
| Surprise | `:-O` `:O` | 😮 |
| Unsure | `:-/` `:/` `:-\` `:\` | 😕 |
| Cry / happy tears | `:'-(` `:'(` / `:'-)` `:')` | 😢 😂 |
| Sunglasses | `8-)` `8)` `B-)` `B)` | 😎 |
| Kiss | `:-*` `:*` | 😗 |
| Angel | `O:-)` `O:)` `0:-)` `0:)` | 😇 |
| Devil / angry | `>:-)` `>:)` / `>:-(` `>:(` | 😈 😠 |
| Sealed lips / embarrassed | `:-X` `:X` / `:-$` `:$` | 🤐 😳 |
| Heart / broken heart | `<3` `</3` | ❤️ 💔 |

The `D`, `P`, `O`, and `X` mouth forms also accept lowercase letters.
Markdown inline code and fenced code
retain literal emoticons. Use `rawmarkers` with `md` or `block` to keep body
emoticons literal; `draw` also preserves them. Emoticons embedded in words or
path segments are left unchanged.

Add `md` (or `markdown`) on a node's attribute line. Every following body line
uses `:` at the same tab indentation as that attribute line:

```text
# Markdown examples
	: fname=markdown.jpg notitle
	# node with markdown
		: md md_width=420
		:
		: # header title 1
		:
		: i'm text of **bolded** text of paragraph.
	# normal sibling
		: node
```

Color Markdown titles with `mt` (Markdown title) selectors on the node's
attribute line. Titles are counted in document order, starting at 1, regardless
of their heading level. `mt[1,5]r` colors the first five titles red;
`mt[1-5]r` is equivalent. Use `mt2b` to color only the second title blue:

```text
	# Colored Markdown headings
		: md noheader mt[1,5]r mt2b
		: # Red heading
		:
		: ## Blue heading
		:
		: # Third title, also red
		:
		: Ordinary text keeps its normal color.
```

All Markdown headings count, including headings inside lists, blockquotes, and
containers. Numbering continues past six titles and restarts for each node.
The outline heading and ordinary body text do not count. Selectors apply only within that node;
outline titles and neighboring nodes keep their own styles. Colors use the
existing theme-aware text codes `r`, `g`, `b`, `y`, `c`, `p`, `k`, and `t`.
Later selectors override earlier ones for overlapping positions. Without an `mt`
attribute, heading colors retain their current behavior.

The outer node title is retained by default. Add `noheader` to an `md`/`markdown`
or `block`/`verbatim` attribute line to show only the body. Attached `symb` icons
remain visible above the body, including their color and size settings:

```text
# Body-only examples
	: fname=body-only.jpg
	# Hidden Markdown heading
		: md noheader symb=book cteal
		: A **Markdown** body with an icon above it.
	# Hidden block heading
		: block noheader symb=star cpeach
		: Plain block body text.
```

Keep the outline heading to identify the node; `noheader` hides it in the rendered
node. Block body selectors such as `l1r` still address the first body line.

Markdown bullet lists support the same callouts as block nodes: put `!` (red),
`?` (yellow), `$` (green), or `@` (cyan) immediately after the bullet, followed by
a space. The marker is hidden and the bullet and paragraph receive a colored
background. Markdown formatting and wrapped continuation lines are preserved;
a blank line or nested bullet ends the highlight.

```text
	# Callouts
		: md noheader symb=book
		: * ! **Warning:** avoid unnecessary queries.
		:   This continuation shares the red background.
		: * ? Check whether a join is needed.
		: * $ One query is sufficient.
		: * @ Additional information.
```

Use `md rawmarkers` to leave callout markers literal, or escape an individual
marker (`* \! literal`). Markers inside code, ordinary paragraphs, and numbered
lists remain literal.

Markdown custom containers use `::: name` and a closing `:::`. Common names
`note`/`info`, `tip`/`success`, `warning`, and `danger`/`error` use cyan, green,
yellow, and red title backgrounds respectively. Other names use a neutral gray.
An optional title follows the name and supports inline Markdown; without one,
the name becomes the title. Container bodies support the usual Markdown blocks.

```text
\t# Migration
\t\t: md
\t\t: ::: warning **Before upgrading**
\t\t: Back up your vault.
\t\t:
\t\t: * [ ] Export Canvas files
\t\t: * [ ] Verify the backup
\t\t: :::
```

For nested containers, use a longer outer fence (`:::: note` … `::::`) around
shorter inner fences (`::: tip` … `:::`). Closing fences must have at least as
many colons as their opener. An unclosed container ends at the end of its parent
block or node. Escape the opener (`\::: note`) or put it inside code to display
it literally. Containers also work inside Markdown lists and blockquotes.

Markdown headings stay inside the node;
an unprefixed outline heading ends the body. Remove only the colon prefix and
one separator space when reading a body: extra indentation and trailing spaces
remain significant. Use a bare `:` for Markdown blank lines. Nest Markdown lists
with spaces **after** the colon, rather than additional outline tabs.

The supported profile is CommonMark with explicit strikethrough, highlight, and table rules,
plus static task-list markers. It renders headings, paragraphs, emphasis, inline
code, nested lists, quotes, separators, fenced/indented code, tables, and explicit
or reference links. Soft breaks become spaces; two trailing spaces or a trailing
backslash produce a hard break. Raw HTML is literal text. Links are styled text,
not clickable links in JPG output. Code is syntax-highlighted through Pygments
and embedded as an image; unknown languages fall back to plain text. The root
`code_theme=` selects the code style.

Add line selectors after a code fence's language, just as on regular code nodes:

````text
# Configuration
    : md noheader md_wrap=off
    :
    : ```ini l5
    : [example]
    : enabled = true
    : retries = 3
    : timeout = 30
    : output = /tmp/example.json
    : ```
````

Selectors apply only to that fence. Ranges (`l[2-5]`), lists (`l[1,3-5]`),
end-relative selectors (`El1`), and color suffixes (`l5r`, `l2g`, `El1b`)
follow the regular code-node rules above, including last-selector precedence.
Line numbers start at the first nonblank code line; internal blank lines count.

In ordinary pipe tables, put `>` alone in a cell to merge it with the cell to
its left, or `\/` alone to merge it with the cell directly above:

```markdown
| Marker        | Purpose                             |
|---------------|-------------------------------------|
| `initialized` | Initialization completed;           |
| \/            | skip initialization on later starts. |
| `ready`       | Startup completed.                  |
```

Here `initialized` spans two rows, while the purpose column keeps two separate
cells. Repeat markers to extend a span further, and combine them to form a
rectangle:

```markdown
| a  | b  | c | d |
|----|----|---|---|
| \/ | e  | > | f |
| \/ | \/ | > | g |
| h  | >  | > | > |
```

`a` spans three rows, `e` spans two rows and two columns, and `h` spans four
columns. Keep the usual Markdown header separator. Merges work in headers and
body rows, retaining the original cell's formatting and alignment. Every
merged area must be rectangular; continue all its covered columns on each
row. A marker without a neighbor above/to the left reports a source error.

Write `` `\/` `` / `` `>` `` or escape them as `\\/` / `\>` to display markers
literally. No extra plugin or fence is needed. Rows containing only continuation
markers collapse because they contain no new content.

To append text while merging upward, end the continuation cell with a
whitespace-separated `\/`:

```markdown
| Marker        | Purpose                                     |
|---------------|---------------------------------------------|
| `initialized` | Initialization completed;                   |
| \/            | skip `worker init` on later starts. \/       |
| `ready`       | Startup completed.                          |
```

Both columns now merge vertically. The purpose cell retains both source
fragments, including their Markdown formatting. With `md_wrap=off`, each
fragment starts on a new line; with wrapping on, they join with a space.
Repeated continuation rows append in source order. The suffix must be outside
inline code and separated from the text by whitespace; an escaped `\\/`
remains literal.

Markdown prose converts `->`, `<-`, `=>`, and `<=` to →, ←, ⇒, and ⇐,
including headings, lists, tables, emphasis, and callout titles. Inline code,
code/diagram fences, and Markdown links keep their literal syntax. Use
`md rawmarkers` to keep prose arrows literal, or escape either character of an
individual arrow, for example `\->` or `-\>`. Longer sequences such as `-->`
and `<==` remain literal.

Angle-bracket autolinks support both HTTP and local-file URLs, for example
`<https://example.org>` and `<file://filename.md>`. File URLs also work in
explicit links (`[notes](file:///home/user/notes.md)`) and reference links,
with the same styling as HTTP links. These links do not load the target file.
Angle-bracket references can also contain spaces, descriptive text, and source
line breaks within the same paragraph. This works for `file://`, HTTP, HTTPS,
other supported URI schemes such as FTP and SSH, and email references.
The whole span uses the usual link color, for example:

```text
	# Reference to notes
		: md noheader md_wrap=off
		: See: <file://notes/project/
		: reference-guide.md
		: 5.2 Configuration overview — detailed notes
		: 10. Additional considerations>
		:
		: <https://example.org/documentation/
		: Deployment and troubleshooting notes>
```

`md_wrap=off` preserves the displayed line breaks; normal wrapping joins those
source lines and wraps the colored text to `mdw`. Code spans and fences keep
this syntax literal. An unclosed span or one separated by a blank paragraph
is not treated as a link.

For embedded images, use a filesystem path such as `![image](images/map.png)`.

Markdown bodies also accept standalone `img...` attachment lines with the same
filters and percentage scaling as ordinary image attachments:

```text
# Image notes
	: md noheader md_wrap=off csand
	:
	: Text before the image.
	:
	: img=photo.png|70
	:
	: img_neg_sk="photo with spaces.png"|50
	:
	: Text after the images.
```

Write these directives in the body after the `md` attribute line. Each image
occupies its own row at that position. Both `=` and `:` separators work, as do
all existing filters and color overlays, such as `img_neg_sk_cblue20=photo.png|50`.
Paths are local filesystem paths, relative to the `.otl` file; quote paths that
contain spaces. Originals stay untouched and transformed/scaled copies are
kept in the render session's temporary directory. With `md_wrap=off`, the image
keeps its requested size; with wrapping enabled, it additionally fits `mdw`.
Attachments work in root and child Markdown bodies, lists, blockquotes, and
containers. Directives inside inline code, fenced code, or indented code remain
literal, and invalid paths or scales report the attachment's outline line.

Markdown list items written with `-` render with a Unicode minus (`−`);
`*` and `+` render with a bullet (`•`). Task items retain the list marker alongside
their checkbox, for example `• ☑ done` or `− ☐ pending`.

Use `==highlighted text==` for a pale yellow background with dark text in the
Markdown body. Highlights can contain other inline formatting, for example
`==important **bold** text==`, and wrap across lines. Use exactly two equals signs
on each side, without spaces just inside the markers. Escaped markers
(`\=\=literal\=\=`), unmatched markers, and markers inside code remain literal.

Use `md_line_spacing` (shortcut `mdlns`) to add space between lines within Markdown paragraphs:
`md md_line_spacing=4` adds a four-point gap between wrapped lines and explicit
Markdown line breaks. The default is `1` point; `mdlns=0` restores the original
font-based line spacing without an added gap. The full name takes precedence
when both forms are supplied.
It applies to prose, headings, table cells, and text within lists or callouts,
including highlighted text, on both regular and root Markdown nodes. It does
not alter code images or the gaps between paragraphs or list items. Values
must be nonnegative; fractional points round up. This adds space and cannot
tighten lines below their existing font-based height.

Use `md_list_spacing` to set the vertical gap between list items in points:
`0` makes a compact list, while `8` adds an eight-point gap. `md_list_indent`
sets the horizontal space reserved for the marker and its gap at each list
level, also in points; larger values indent nested lists further. A minimum
width is retained so the bullet or number fits. Both options accept nonnegative
numbers (fractional values round up) and apply to bullet, numbered, and task
lists, including nested lists and callouts. Both default to `0`, giving compact
lists with the minimum space needed for their markers. They also work on root
Markdown nodes. The default layout is equivalent to `mdls=0 mdlns=1 mdli=0`.

Short aliases are available: `mdls` for `md_list_spacing`, `mdli` for
`md_list_indent`, and `mdw` for `md_width`. For example,
`md mdw=420 mdls=0 mdli=20`. If both forms are supplied, the full name takes
precedence.

```text
	# Compact list
		: md noheader md_list_spacing=0 md_list_indent=20
		: * First item
		:   - Nested item
		: * Second item
```

For a diagram-only node, use the `mermaid` body attribute. Every body line is
raw Mermaid syntax; no Markdown fences are needed. The outline heading identifies
the node in the source but is always hidden in the rendered node:

```text
\t# Deployment diagram
\t\t: mermaid ccyan
\t\t: flowchart LR
\t\t:     A[Build] --> B[Test] --> C[Deploy]
```

Standalone Mermaid nodes use Pele at the diagram's natural size, without width
or height limits or automatic image scaling. `mdw`/`md_width` does not constrain
these nodes; the node grows to fit the complete diagram. Colors, borders, icons,
and child nodes are supported. The node background is transparent unless a color
attribute such as `ccyan` or `bg="#123456"` is supplied. Root nodes also default
to transparent, with `ccyan` or `root_bg=` available to set a background. Root nodes
can also use `mermaid`, with their heading and output title hidden. `mermaid`,
`md`, `code`, `block`/`verbatim`, and `draw` are mutually exclusive body modes.

Markdown nodes support TeX math with **MathJax**: `$...$` for inline equations
and `$$...$$` for display equations. A display equation can occupy one line
or span multiple colon-prefixed lines:

```text
# Equations
	: md noheader md_wrap=off
	:
	: Energy $E=mc^2$ and a fraction $\frac{a}{b}$ appear alongside text.
	:
	: $$
	: \sum_{k=1}^{n} k = \frac{n(n+1)}{2}
	: $$
```

Use single backslashes for TeX commands in `.otl` files, as in `\frac` above.
Inline math also works in headings, lists, table cells, blockquotes, highlights,
and Markdown containers. Equations inherit the text size and color at their
location; MathJax supplies its own mathematical font. Common TeX/AMS notation,
fractions, roots, sums, matrices, aligned equations, and local `\newcommand`
definitions are supported. Macros are scoped to each equation.

Keep inline delimiters adjacent to their contents: `$x$`, rather than `$ x $`.
Escape literal dollar signs as `\$`; ordinary currency such as `$5 and $10`
stays text, as do currency suffixes such as `12 k$`. An opening `$` must not
follow a letter, digit, or underscore directly. Inline code and code fences
retain literal math syntax, and the existing `$` list callout marker continues
to work. The `rawmarkers` option preserves emoticons and arrows but still
permits equations.

Math is rendered locally through Node and MathJax into self-contained SVG,
then transparent PNGs for Graphviz. It needs no browser or TeX installation.
Repeated identical equations at the same size, color, and inline/display mode
reuse their image within a render session. Ordinary Markdown does not invoke
MathJax. Invalid equations and missing rendering tools report the outline
location. With wrapping enabled, inline equations stay intact while surrounding
text wraps, and oversized display equations fit the Markdown width. With
`md_wrap=off`, equations retain their natural size and can expand the node.

Mermaid fences in Markdown nodes render as diagrams using
[Obsidian's Pele](https://github.com/obsidianmd/pele):

```text
\t# Deployment
\t\t: md noheader mdw=500
\t\t: Before deployment:
\t\t:
\t\t: ```mermaid
\t\t: flowchart LR
\t\t:     A[Build] --> B[Test] --> C[Deploy]
\t\t: ```
```

Pele runs locally through Node without a browser. Its SVG output is converted
to a transparent PNG with `rsvg-convert`. With `md_wrap=on`, fenced diagrams
inside `md` nodes fit the available `mdw` and the Markdown image height limit.
With `md_wrap=off`, they keep their natural width and height, and the Markdown
node grows to fit the diagram. Standalone `mermaid` nodes always keep their
natural size.
Fences also work in root nodes, containers, lists, and blockquotes. Diagram
directions are preserved; very large fenced diagrams are scaled down only when
wrapping is enabled. Diagram labels use the containing node's font family and
text size, including font attributes such as `fontmono` and `fontserif`.
Both Mermaid and Svgbob use the containing node's text size by default.
`mermaid_font=on` (the default) also inherits its font family. Set
`mermaid_font=off` on an `md` or `mermaid` node to use Pele's font family;
the size still follows the node unless `mermaid_font_size` overrides it:

```otl
\t# Diagram with Pele fonts
\t\t: mermaid mermaid_font=off
\t\t: flowchart LR
\t\t:   A[Start] --> B[Finish]
```

The option applies only to diagrams in that node, including root nodes and
diagrams nested inside Markdown containers, lists, or blockquotes.
Use `mermaid_font_size=24` to override the diagram text size while retaining
the inherited font family. The value must be a positive finite number;
fractional sizes are supported. Without this attribute, the node's text size
is passed to Pele, including with `mermaid_font=off`. An explicit
`mermaid_font_size` overrides only the diagram's size.

```text
	# Larger Mermaid labels
		: mermaid mermaid_font_size=24
		: flowchart LR
		:   A[Build] --> B[Deploy]
```

The option works on standalone `mermaid` nodes and on `md` nodes for their
Mermaid fences, including nested fences and root nodes. Pele recalculates the
layout for the chosen text size. Use `md_wrap=off` to retain that size in
Markdown fences; fitting a diagram to `mdw` can reduce its displayed text size.

Mermaid shape borders use the containing node's text color by default
(`mermaid_border=foreground`), matching Svgbob's default line coloring.
Use `mermaid_border=theme` to select the active theme's separate border color.
You can also specify a palette color with a shade offset, such as
`mermaid_border=cblue-10`, or a literal `mermaid_border=#000000`.

```text
	# Stronger diagram borders
		: md md_wrap=off mermaid_border=foreground
		: ```mermaid
		: flowchart LR
		:   A[Build] --> B[Deploy]
		: ```
```

This option works on standalone `mermaid` nodes and Mermaid fences in `md`
nodes, including root nodes, nested fences, and sketch rendering. It changes
the default shape border color; connector and text colors retain their existing
settings. Explicit Mermaid `stroke:` styles override it. Each node's setting
is independent of its siblings and descendants.

Mermaid fences inside an `md` node can also override settings per diagram.
Put options after `mermaid` on the opening fence:

````text
	: md md_wrap=off mermaid_font_size=18
	:
	: ```mermaid mermaid_sketch=on mermaid_roughness=1.5 mermaid_border=foreground
	: flowchart LR
	:   A[Build] --> B[Deploy]
	: ```
	:
	: ```mermaid mermaid_sketch=off mermaid_font=off mermaid_font_size=24 mermaid_border=theme
	: flowchart LR
	:   A[Review] --> B[Publish]
	: ```
````

Supported fence options are `mermaid_font`, `mermaid_font_size`,
`mermaid_border`, `mermaid_sketch`, and `mermaid_roughness`. Omitted options
inherit the containing node's settings. Overrides affect only that fence,
including fences nested in lists, blockquotes, or containers. A bare `mermaid`
fence uses the node defaults. `mermaid_border=theme` restores theme borders even
if the node sets another color; explicit diagram `stroke:` styles still win.
`mermaid_font=on` restores the node's font family when the node sets
`mermaid_font=off`. Invalid options report the opening fence's source location.
`md_wrap` remains a node-level setting, and Mermaid frontmatter stays in the
fence body as usual.

Use `mermaid_sketch=on` for hand-drawn borders and connectors in Pele diagrams.
This applies to standalone `mermaid` nodes and Mermaid fences inside `md` nodes,
including root nodes and nested fences. Sketching is off by default; use
`mermaid_sketch=off` to disable it. `mermaid_roughness` accepts finite values
from `0` to `5`, with `1` as the default; try `0.5` for subtler strokes or `2`
for stronger irregularity.

```text
	# Sketchy workflow
		: mermaid mermaid_sketch=on mermaid_roughness=1
		: flowchart LR
		:   A[Build] --> B{Ready?}
		:   B --> C(Deploy)
		:   style A fill:ccyan,stroke:cblue
```

Sketching uses the optional Rough.js dependency (`npm ci`), after Pele lays out
the diagram. Text, fonts, fills, theme colors, and arrowheads are preserved.
Existing Mermaid font controls still apply. The canvas expands if needed to
avoid clipping sketch strokes; this does not scale the diagram. Markdown width
fitting still applies with `md_wrap=on`; use `md_wrap=off` for natural size.
Sketch settings participate in the image cache and strokes use a fixed seed.
This is an SVG effect in our Pele integration; it does not depend on Pele
supporting Mermaid's `config.look: handDrawn` setting.

Use `mermaid_align=center` on the Markdown node attribute line to center fenced
Mermaid diagrams within the available content width, for example
`: md noheader md_wrap=off mermaid_align=center`. Supported values are
`left` (the default), `center`, and `right`.

Repeated identical diagrams at the same width, font, size, and palette reuse their rendered image
within the render session. Both standalone Mermaid nodes and fenced diagrams
automatically follow the active mindmap theme (`--theme` or root `theme=`): text,
arrows, borders, node fills, subgraph fills, accents, and chart series colors
come from that palette. Explicit colors in Mermaid `style`, `classDef`, or
chart palette settings override the theme. The surrounding image stays transparent.
Color values in Mermaid `style`, `classDef`, and `linkStyle` declarations can
also use mindmap color tokens:

```mermaid
flowchart LR
  id1[Start] --> id2[Finish]
  style id1 fill:ccyan,stroke:cred-10,stroke-width:4px
  classDef done fill:cgreen10,stroke:cblue,color:cblack
  class id2 done
  linkStyle 0 stroke:cviolet-10,stroke-width:2px
```

These tokens follow the active theme's regular node fill palette, including
in `linkStyle` strokes and explicit `mermaid_border` colors. Existing aliases,
brightness adjustments (`cred-10`, `cgreen10`), and `ctrans` are supported.
Hex values, CSS color names, and diagram labels retain their existing meaning.
Other code fences keep their syntax highlighting. Mermaid syntax errors and
missing dependencies produce an error identifying the outline node and fence
line. Pele supplies the diagram layout and styles; it does not guarantee the
same appearance as Mermaid.js. External images and interactive links within
diagrams are disabled for this static output.

Use `md_wrap=off` to preserve source newlines and disable automatic text wrapping
for an individual Markdown node. The text width fits the longest rendered line,
including list markers and indentation, rather than reserving `mdw`. Long lines
can exceed `mdw`, and short lines can produce a narrower node. Lists remain
left-aligned when other paragraphs or headings are wider than the list. Markdown
formatting, headings, and blank-line paragraph boundaries still work. This also
works on root Markdown nodes. `md_wrap=on` (the default) joins ordinary paragraph
lines with spaces and wraps text to the target width. Mermaid and Svgbob
diagrams, fenced code, and indented code blocks keep their natural width and
height when wrapping is off, including inside lists, quotes, and containers.
The node expands to fit
these blocks instead of shrinking them to `mdw` or the usual image-height cap.
With wrapping on, they continue to fit `mdw`. Ordinary Markdown image sizing
continues to follow `mdw` in either mode.

```text
\t# Project setup
\t\t: md noheader fontmono mdw=450 md_wrap=off
\t\t: #### Setup commands
\t\t:
\t\t: python -m venv .venv
\t\t: source .venv/bin/activate
\t\t: python -m pip install -r requirements.txt
```

`md_width=420` sets the target body width in points. By default, prose wraps while retaining
inline styles; lists use hanging indentation and table columns share the available
width. An indivisible word or inline-code span may exceed that width. Fenced and
indented code are left-aligned and centered vertically within their cells, and
use transparent backgrounds so the node background shows through;
syntax colors still follow the code theme. Code and local images are scaled down
to fit. Markdown image syntax is supported for one
image in its own paragraph; relative paths resolve against the `.otl` file.
Remote images are not downloaded. Missing images produce a source-located error.

Normal node colors, borders, icons, and edges still work. Use `hl1w2fmld`, for
example, to style the second word of the first **outer title** line. Body line/word
selectors (`l...` and `w...`) are rejected on Markdown nodes: use Markdown markup
for the body. The existing selector behavior on ordinary nodes is unchanged.
`md`, `code`, `block`, and `draw` cannot be combined on the same node.

Root Markdown uses the same body syntax. The attribute line containing `md` ends
the root's attribute group; subsequent colon-prefixed lines are body text:

```text
# Root title
# second title line
	: fname=mindmap.jpg notitle
	: theme=github-light root_symb=book
	: md hl2fm md_width=400
	: ## Heading inside the root
	:
	: A **Markdown** paragraph.
	# Child
		: node
```

See [examples/markdown.otl](examples/markdown.otl) for a complete example. Render it
from the example directory with `gvmm -f markdown.otl`, or choose an explicit
output with `gvmm -f examples/markdown.otl -i /tmp/markdown.jpg`.

## Svgbob nodes

ASCII diagrams can use [Svgbob](https://github.com/ivanceras/svgbob), either as
`svgbob` fences inside Markdown or as standalone `svgbob` nodes:

````otl
	# Diagram in Markdown
		: md noheader md_wrap=off ctrans
		:
		: ```svgbob
		: +---------+     +----------+
		: | outline |---->| renderer |
		: +---------+     +----------+
		: ```
	# Diagram only
		: svgbob
		: +-----+     +-----+
		: | SVG |---->| PNG |
		: +-----+     +-----+
````

The optional installer builds upstream commit
`6d00ad9b1b091eb08f0a149cc58d1abf24a30859` from `master`, pinned in
`tools/svgbob-revision.txt`, using its locked Cargo dependencies. No browser or
Node.js is needed for Svgbob. Wheel users can install `svgbob_cli` on PATH, or
run from a directory containing `.tools/svgbob/bin/svgbob_cli`.

Svgbob preserves source whitespace and uses a monospace font to keep its
character grid aligned. Text, lines, and solid shapes use the node's foreground
color (the theme's text color unless overridden with `fg=`). SVG intermediates
are converted into transparent PNGs and cached within the render session.
Standalone nodes discard their heading, default to a transparent background,
and retain their natural dimensions. A color attribute such as `ccyan` sets the
surrounding node's background. Fences fit `mdw` with `md_wrap=on`; with
`md_wrap=off`, they retain natural dimensions and the node expands to fit them.
Root nodes and fences nested in lists, blockquotes, and containers also work.
Use `svgbob_align=center` on an `md` node to center its fenced Svgbob diagrams
within the Markdown content width. `svgbob_align=left` is the default;
`svgbob_align=right` is also supported. This affects only Svgbob image placement,
including fences inside lists, blockquotes, or callouts, within their containing
block. It leaves prose alignment and diagram size unchanged, and works with
both `md_wrap=on` and `md_wrap=off`. The setting is local to the node.

```text
# noheader
	: md md_wrap=off noheader ctrans svgbob_stroke_width=1 svgbob_align=center
	:
	: * A longer explanation stays left aligned above the diagram.
	:
	: ```svgbob
	: +--------+     +--------+
	: | input  |---->| output |
	: +--------+     +--------+
	: ```
```

Use `svgbob_fill=ccyan` to set the default fill of closed diagram shapes.
It works on standalone `svgbob` nodes and on `md` nodes for their Svgbob fences.
Colors can be mindmap tokens (including shades such as `cblue10`), literal
colors such as `#dffdfa`, or quoted gradients such as
`svgbob_fill="linear-gradient(ccyan, cblue)"`. The default without this attribute
remains transparent. Use `svgbob_fill=none` or `svgbob_fill=ctrans` for an explicit
transparent default.

Legend fill rules override this default, including `fill: none` for individual
transparent shapes. Text, connector strokes, arrowheads, and the outer diagram
canvas keep their existing colors. The setting is local to the node and does
not change the node's own background color. Connected rectangular and rounded rectangular outlines are also recovered for
filling, preserving corner radii and outgoing connectors. Open contours are not
automatically closed.

```text
# Example
	: md noheader md_wrap=off svgbob_fill=ccyan
	:
	: ```svgbob
	: +------------+    +------------+
	: | default    |--->| override   |
	: |            |    |  {special} |
	: +------------+    +------------+
	:
	: # Legend:
	: special = { fill: cred; }
	: ```
```

Use `svgbob_background=cblue` (alias `svgbob_bg=cblue`) to color the entire Svgbob diagram canvas,
independently of the containing node's background. The canvas is transparent
by default. Palette colors and shade offsets, literal colors, and gradients
are supported; use `svgbob_background=ctrans` to restore transparency.

````text
# Diagram notes
	: md cred md_wrap=off svgbob_background=cblue svgbob_fill=cwhite
	:
	: This text stays on the red Markdown node background.
	:
	: ```svgbob
	: +------------+    +------------+
	: | default    |--->| tagged     |
	: |            |    |        {s} |
	: +------------+    +------------+
	:
	: # Legend:
	: s = { fill: cgreen; }
	: ```
````

Here the diagram canvas is blue, ordinary boxes are white, and the tagged box
is green. `svgbob_background` works on standalone Svgbob nodes and as a
per-fence override inside Markdown nodes, including with sketch rendering.
It changes only the diagram canvas; `svgbob_fill` and legend styles still
control individual shapes. Quote gradient values containing spaces, for example
`svgbob_background="linear-gradient(to right, cblue, ccyan)"`.

Svgbob fences inside an `md` node can override settings independently. Put
options after `svgbob` on the opening fence line:

````text
	: md md_wrap=off svgbob_fill=ccyan
	:
	: ```svgbob svgbob_stroke_width=1 svgbob_align=center svgbob_fill=cwhite svgbob_sketch=on svgbob_font_size=18
	: +-----------+
	: | diagram A |
	: +-----------+
	: ```
	:
	: ```svgbob svgbob_fill="linear-gradient(ccyan, cblue)" svgbob_sketch=off
	: +-----------+
	: | diagram B |
	: +-----------+
	: ```
````

Supported fence options are `svgbob_stroke_width`, `svgbob_align`, `svgbob_fill`,
`svgbob_sketch`, `svgbob_roughness`, `svgbob_font_size`, and
`svgbob_background` (or `svgbob_bg`). Omitted options
inherit the containing node's settings; overrides apply only to that fence.
A bare `svgbob` fence uses all node defaults. Quote values containing spaces,
such as gradients. Legend styles still override the default fill. This also
works in lists, blockquotes, and Markdown containers. Invalid options report
the opening fence's source location. `md_wrap` stays a node-level setting.

Use `svgbob_sketch=on` for hand-drawn borders and connectors. Adjust their
irregularity with `svgbob_roughness=0.5` (subtle), `1` (default), or `2` (stronger);
the accepted range is 0–5. Sketching is off by default. Text, solid/gradient
fills, and arrowheads keep their existing rendering. A fixed seed makes repeated
renders consistent. The canvas can expand slightly to include the rough strokes.
It works on standalone Svgbob nodes and Markdown fences, with node-local settings.

```text
# Diagram
	: md noheader md_wrap=off svgbob_sketch=on svgbob_roughness=1 svgbob_fill=ccyan
	:
	: ```svgbob
	: +---------+     +---------+
	: | input   |---->| output  |
	: +---------+     +---------+
	: ```
```

Sketching requires Node.js and the optional [Rough.js](https://roughjs.com/) dependency. Run `npm ci`
in this repository, or `npm install roughjs@4.6.6` in a wheel project's working
directory. Regular Svgbob rendering continues to work without Node.js/Rough.js.

With `svgbob_sketch=on`, Svgbob text prefers **Comic True Mono** when fontconfig
finds that installed family, falling back to **DejaVu Sans Mono** if unavailable.
With sketching off, it always uses **DejaVu Sans Mono**. The selected font is used
for both standalone nodes and Markdown fences, label bounds, and the image
cache key. Configure these families with `SVGBOB_FONT` and
`SVGBOB_FALLBACK_FONT` in [constants.py](graphviz_mindmaps/constants.py).
This does not change fonts in other node types.

Use `svgbob_stroke_width=1` for thinner lines or `svgbob_stroke_width=4` for
thicker lines. The default remains `2`. Values must be finite and nonnegative;
fractions such as `0.5` are supported. Set the attribute on a standalone
`svgbob` node or on an `md` node to affect its Svgbob fences, including nested
fences. The option is local to that node and does not change the diagram's
dimensions or text size. With `md_wrap=on`, fitting the rendered image to `mdw`
also scales its visible strokes.

Svgbob inherits the containing node's text size by default. Use
`svgbob_font_size=18` to override it for diagrams; values must be positive
integers. The selected size scales the character grid,
boxes, and arrows proportionally with the text, while keeping the configured
stroke width. It works on standalone `svgbob` nodes and on `md` nodes for their
Svgbob fences, including nested fences and root nodes. The setting is local to
each node. For example:

```text
	# Larger diagram text
		: svgbob svgbob_font_size=18 svgbob_stroke_width=1
		: +---------+     +----------+
		: | outline |---->| renderer |
		: +---------+     +----------+
```

With `md_wrap=on`, fitting the image to `mdw` can reduce the displayed text size.
Use `md_wrap=off` to retain the requested size in Markdown fences.

Svgbob's native `{tag}` markers and `# Legend:` styles support the same theme
color tokens as Mermaid: `ccyan`, `cred-10`, aliases such as `corange`, and
`ctrans`. Tokens use the block/Markdown fill palette, with regular node fills
for colors such as `cblack` and `cgrey`. They work in color declarations such
as `fill` and `stroke`; labels and tag names remain literal.
Tagged rectangular boxes also retain their styles when arrows touch their
borders; the tag itself is hidden from the rendered label.

The renderer also supports linear and radial gradients in `fill` or `stroke`:

```svgbob
+------------------+
|{service}         |
| API gateway      |
+------------------+

# Legend:
service = { fill: linear-gradient(90deg, ccyan, cblue); stroke: ccyan-100; }
```

- `linear-gradient(90deg, ccyan, cblue)` runs left to right.
- `linear-gradient(to bottom, cgreen, cwhite)` runs top to bottom, the default
  direction when none is specified.
- `radial-gradient(cwhite, cpeach)` runs from the center outward.
- `linear-gradient(90deg, ccyan, ctrans)` fades to transparency.

Gradients accept two or more evenly spaced color stops. Stops can use mindmap
tokens, hex colors, CSS color names, or `rgb(...)`. Linear directions accept
degrees or `to top`, `to right`, `to bottom`, `to left`, and diagonal combinations.
Solid CSS colors continue to work. Explicit styles override the diagram's
foreground setting, and rendered images are cached separately for each palette.
The colored event-driven platform in [examples/svgbob.otl](examples/svgbob.otl)
demonstrates gradients, color aliases, shade adjustments, and transparency
alongside the original monochrome architecture diagram.

The `svgbob`, `mermaid`, `md`, `code`, `block`, and `draw` body modes are mutually
exclusive. See [examples/svgbob.otl](examples/svgbob.otl) for a complete example.

## Montage

Bundled template example: [view the full-size Montage JPG](templates/Montage/final_montage.jpg).
**Large image:** opening it may take time and use substantial memory.

Sources: [montage.yml](templates/Montage/montage.yml) and
[mindmap-01.otl](templates/Montage/mindmap-01.otl).

Build a montage from a YAML file:

```bash
montage -o output.jpg montage.yml
montage -s 80 -b '#4b5262' -o output.jpg montage.yml
```

Montages use PNG intermediates and apply `-s` before encoding the final image,
so an unscaled layout can exceed JPEG's 65,500-pixel dimension limit when the
scaled result fits. Titles are included before scaling. If the requested JPG
still exceeds that limit, use a smaller scale or select a `.png` output to keep
the full dimensions. Failed renders preserve the previous output file.
Some viewers have stricter limits: feh/Imlib2 can reject images above 32,767
pixels in either dimension even when the JPEG is valid. Montage preserves the
requested scale and does not shrink output to accommodate viewer limits.

### Montage caching

Montage caching is enabled by default. SQLite stores recipes, dependencies, and
source observations; immutable image files store the rendered artifacts. The
cache lives in `${XDG_CACHE_HOME:-~/.cache}/graphviz-mindmaps/montage/v1/` and is
intended for a local disk.

Every run checks source contents with SHA-256. If nothing changed, montage
reuses the final image without repeating image rendering. When one input
changes, it reuses independent transforms, columns, and rows, then rebuilds the
affected ancestors and final export. Title-only changes reuse the raw canvas;
scale-only changes reuse the full-size titled canvas. Image dimensions and
requested scale are preserved.

```bash
montage --cache-explain --cache-stats -o output.jpg montage.yml
montage --cache=off -o output.jpg montage.yml
montage --cache-dir /local/ssd/montage-cache --cache-max-bytes 10737418240 -o output.jpg montage.yml
```

`--cache-max-bytes` sets the retained-image budget (10 GiB by default). Objects
larger than one quarter of that budget are rendered but not retained. Least
recently used objects are evicted automatically after cache writes and when a
build closes; manual pruning is optional. Active builds can temporarily use
additional space for private inputs and results. Cache failures fall back to
ordinary rendering; missing source files remain errors. `-n` also materializes
named nested montage images when the final export is cached.

Inspect the existing cache without supplying a montage file or rendering:

```bash
montage cache-stats
montage cache-stats --limit 10
montage cache-stats --cache-dir /local/ssd/montage-cache --json
# Through the pyenv wrapper:
gvmm-exe.py montage cache-stats
```

The report shows image-file bytes, index/WAL and staging sizes, available,
evicted, missing, and size-mismatched objects, recipes by operation, largest
images with their paths and dimensions, and recent build timings and hit counts.
Columns are labeled `column/group`. Multiple recipes can share one image, so
per-operation byte totals can overlap. Sizes count encoded file bytes, rather
than filesystem allocation or decoded pixel memory. The budget shown is the
current 10 GiB default; individual builds can override it. Inspection does not
render, prune, or check every image checksum, and files can change during an
active build.

Prune cached images without rebuilding a montage:

```bash
# Preview pruning to the default 10 GiB budget, then apply it:
montage cache-prune --dry-run
montage cache-prune

# Keep at most 5 GiB, evicting least recently used images first:
montage cache-prune --max-bytes 5368709120

# Remove images last used more than 30 days ago:
montage cache-prune --older-than 30

# Preview or clear all cached images:
montage cache-prune --all --dry-run
montage cache-prune --all

# Custom cache and machine-readable preview:
montage cache-prune --cache-dir /local/ssd/montage-cache --older-than 30 --dry-run --json
```

`--older-than` takes days, including fractional days, and uses the object's last
recorded access time. Used alone, it applies only the age cutoff; combine it with
`--max-bytes` to remove old images first and then enforce a size budget. Size
limits count unique encoded image files, so shared recipe results are removed
only once. Pruning also removes inactive staging files, untracked/evicted image
files, and size-mismatched objects, and marks missing object records evicted.

These commands take an exclusive maintenance lock. If a build or another
maintenance command is active, pruning reports `cache is busy` and removes
nothing; retry after it finishes. `--dry-run` previews file removals without
deleting files or updating index records. Pruning retains recipes, build history,
source files, project outputs, and lock files. Retained parent images remain
usable even if their intermediate children are pruned; missing artifacts are
rendered again when needed. Through the wrapper, use
`gvmm-exe.py montage cache-prune` with the same options.

`--cache-explain` reports source changes and operation hits/misses;
`--cache-stats` reports evaluated hits, render counts by operation, and timing.
Repeated identical operations are reused within one invocation even with
persistent caching disabled. Sources that change between checking and rendering
produce a clear error; run the command again after the inputs settle.

Montage YAML supports image entries, joined image groups, row breaks, and nested submontages:

```yaml
title: simple montage
entries:
  - image: mindmap-01.jpg
  - image_negate: mindmap-02.jpg|50
  - image_negate_contrast: mindmap-02.jpg
  - image_gray: mindmap-03.jpg
  - image_negate_gray: mindmap-04.jpg
  - image_negate_gray_contrast: mindmap-04.jpg
  - image_sketch: mindmap-03.jpg
  - image_negate_sketch: mindmap-04.jpg
  - image_negate_gray_contrast_sketch: mindmap-04.jpg|50
  - join: [mindmap-01.jpg, mindmap-02.jpg]
  - new_row: true
  - submontage:
      title: nested montage
      entries:
        - join: [detail-01.jpg, detail-02.jpg]
```

Column entries (`column` and its alias `join`) accept plain filenames, scaled
images, and filtered image mappings. Each item is processed before the images
are stacked vertically:

```yaml
entries:
  - column:
      - image_negate_sketch: photo-01.png|70
      - image: photo-02.png|50
      - photo-03.png
  - column: [photo-04.png|80, photo-05.png]
```

The same transform names work inside columns as at the top level, including
`image_negate`, `image_sketch`, and `image_negate_gray_contrast_sketch`.
A `|percent` suffix also works on plain image entries, inside or outside a
column. Scaling preserves aspect ratio and leaves the original image intact.
Transforms and resized images participate in montage caching: changing one
item rebuilds its column and the operations above it while reusing independent
columns. `copy-mm` and `move-mm` include the original source files.

Add a title bar to an image:

```bash
montage-title -s s -t "Title" image.jpg
montage-title -s m -t "Title" input.jpg output.jpg
```

Title rendering draws the frame directly on the destination canvas to avoid
full-size RGB and bordered copies. PNG title artifacts use fast, lossless
compression, trading larger encoded files for faster generation. JPEG settings,
title placement, colors, and image dimensions are preserved.

## License

Licensed under the Apache License, Version 2.0.
See [LICENSE](/home/daniel/my_work/git.graphviz-mindmaps/graphviz-mindmaps/LICENSE).
