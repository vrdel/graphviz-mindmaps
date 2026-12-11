import math
import os
import re

from graphviz_mindmaps.constants import (
    arrcolors,
    edgecolors,
    edgeends,
    edgestyles,
    font,
    fontcolor,
    fontstyle,
    linecolors,
    nodetype,
    subgraphcolors,
    vrbtcolors,
)
from graphviz_mindmaps.render.image_transform import (
    IMAGE_TRANSFORM_KEY_PATTERN,
    IsImageTransformKey,
    ParseImageTransformKey,
    ParseImageTransformSpec,
    TransformImage,
)
from graphviz_mindmaps.render.colors import ResolveGraphvizColorShade
from graphviz_mindmaps.render.arrow_routing import ParseArrowRoute, ParseArrowStyle

fontface = {
    "fd": font["comic"],
    "fm": font["mono"],
    "fa": "Dejavu Sans",
    "fe": "Dejavu Serif",
}

def RenderTransformedImage(image, transform_key, gen_img_path, tmpdir, tempfile_module):
    if not tmpdir:
        tmpdir.append(tempfile_module.mkdtemp())

    image, scale_percent = ParseImageTransformSpec(image)
    source = gen_img_path(image)
    suffix = os.path.splitext(source)[1] or ".jpg"
    output = os.path.join(
        tmpdir[-1],
        "%s-%s%s" % (transform_key, next(tempfile_module._get_candidate_names()), suffix),
    )
    transform_options = ParseImageTransformKey(transform_key)
    if transform_options is None:
        raise ValueError("invalid image transform: %s" % transform_key)
    overlay_token = transform_options.pop("overlay_token", None)
    if overlay_token is not None:
        transform_options["overlay_color"] = ResolveVerbatimFillColorToken(overlay_token, vrbtcolors)
    TransformImage(
        source,
        output,
        scale_percent=scale_percent,
        **transform_options,
    )
    return output


def NormalizeColorToken(token):
    aliases = {"corange": "corang", "claven": "clavender", "cyellow": "cyello",
               "csalmo": "csalmon", "cturqu": "cturquoise", "cviole": "cviolet"}
    match = re.fullmatch(r"(corange|claven|cyellow|csalmo|cturqu|cviole)(-?[0-9]+)?", token)
    if match:
        return aliases[match.group(1)] + (match.group(2) or "")
    return token


def ResolveColorNodeTypeToken(token, nodetype):
    token = NormalizeColorToken(token)
    if token in nodetype:
        return token

    aliases = {"nodes": "node"}
    match = re.match(
        r"^(c(?:green|cyan|blue|pink|red|yello|orang|black|grey|teal|mint|lavender|peach|sand|coral|salmon|turquoise|violet|olive|beige)|impor|impog|impob|impoy|quest|commen|check|todo|title|node|nodes)(-?[0-9]+)$",
        token,
    )
    if not match:
        return None

    base = aliases.get(match.group(1), match.group(1))
    if base not in nodetype:
        return None

    delta = int(match.group(2))
    fill_match = re.search(r'fillcolor="(#?[0-9A-Fa-f]{6})"', nodetype[base])
    if not fill_match:
        return None

    rgb = fill_match.group(1).lstrip("#")
    channels = [int(rgb[0:2], 16), int(rgb[2:4], 16), int(rgb[4:6], 16)]
    shifted = [min(255, max(0, channel + delta)) for channel in channels]
    newfill = "#%02x%02x%02x" % (shifted[0], shifted[1], shifted[2])

    nodetype[token] = nodetype[base].replace(fill_match.group(1), newfill, 1)
    return token


def ResolveNodeColorValue(value, node_types):
    """Resolve palette colors to regular-node fills; preserve literal colors."""
    if re.fullmatch(r'c[a-z]+(?:-?\d+)?', value):
        color_type = ResolveColorNodeTypeToken(value, node_types)
        if color_type:
            fill = re.search(r'fillcolor="([^"]+)"', node_types[color_type])
            if fill:
                return fill.group(1)
    return ResolveGraphvizColorShade(value)


def ResolveVerbatimFillColorToken(token, vrbtcolors):
    token = NormalizeColorToken(token)
    if token in vrbtcolors:
        return vrbtcolors[token]

    match = re.match(
        r"^(c(?:def|green|cyan|blue|pink|red|yello|orang|white|teal|mint|lavender|peach|sand|coral|salmon|turquoise|violet|olive|beige))(-?[0-9]+)$",
        token,
    )
    if not match:
        return None

    base = match.group(1)
    if base not in vrbtcolors:
        return None

    delta = int(match.group(2))
    rgb = vrbtcolors[base].lstrip("#")
    channels = [int(rgb[0:2], 16), int(rgb[2:4], 16), int(rgb[4:6], 16)]
    shifted = [min(255, max(0, channel + delta)) for channel in channels]
    newfill = "#%02x%02x%02x" % (shifted[0], shifted[1], shifted[2])

    vrbtcolors[token] = newfill
    return newfill


def ParseEdgeWeight(value, name='edge_weight'):
    value = str(value).strip()
    if not re.fullmatch(r'[0-9]+', value):
        raise ValueError(f'{name} must be a nonnegative integer')
    return str(int(value))


def ResolveSubgraphTitleColor(value):
    # Match regular nodes; keep existing block-only tokens such as cwhite.
    from graphviz_mindmaps.render.diagram_colors import DiagramColorTokens, ResolveDiagramColor
    value = value.strip()
    color = ResolveNodeColorValue(value, nodetype)
    if color == value:
        color = ResolveDiagramColor(value, DiagramColorTokens())
    if not re.fullmatch(r'#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?|[a-zA-Z][a-zA-Z0-9_]*', color):
        raise ValueError('sgtitle must be a color token, color name, or #RRGGBB[AA]')
    return color


def ResolveBaseNodeTypeToken(token):
    match = re.match(r"^(impor|impog|impob|impoy|quest|date|title|link|saying)(-?[0-9]+)$", token)
    if match:
        return match.group(1)
    return token


def ResolveSymbolNames(spec, symbol_map):
    aliases = {
        "info": "info-circle",
        "quest": "question-circle",
        "warn": "warning",
    }

    resolved = []
    for name in spec.split(':'):
        name = name.strip()
        if not name:
            continue
        if name in symbol_map:
            resolved.append(name)
            continue
        aliased = aliases.get(name)
        if aliased and aliased in symbol_map:
            resolved.append(aliased)
    return resolved


def ParseAttributeLine(k, tonode, bgcolor, *args, wordfont=None):
    (
        wordcolor, wordfsize, wordfstyle,
        linecolor, linefsize, linefstyle, linefont,
        arrlines, arrend,
        sgcolor, sgtitle, sgstyle,
        edgecolor, edgestyle, edgend, edgethick, edglabel,
        symbcolor, symbsize, linedate,
    ) = args

    def ParseIdxSpec(spec, prefix):
        idx = []
        if not spec:
            return idx
        end_mode = prefix.startswith("E")

        def ParseSingleIdx(part):
            part = part.strip()
            if not part:
                return None
            nm = re.match(r"^([0-9]+)$", part)
            if nm:
                n = int(nm.group(1))
                return -n if end_mode else n
            return None

        body = spec[len(prefix):]
        if body.startswith("[") and body.endswith("]"):
            body = body[1:-1]
            for part in body.split(","):
                part = part.strip()
                if not part:
                    continue
                if "-" in part:
                    nm = re.match(r"([0-9]+)-([0-9]+)", part)
                    if nm:
                        s = int(nm.group(1))
                        e = int(nm.group(2))
                        if s <= e:
                            for i in range(s, e + 1):
                                idx.append(-i if end_mode else i)
                        else:
                            for i in range(s, e - 1, -1):
                                idx.append(-i if end_mode else i)
                else:
                    parsed = ParseSingleIdx(part)
                    if parsed is not None:
                        idx.append(parsed)

        else:
            parsed = ParseSingleIdx(body)
            if parsed is not None:
                idx.append(parsed)

        return idx

    def ParseLineIdxSpec(spec):
        header = False
        for prefix in ("Ehl", "hl", "Eh", "h", "El", "l"):
            if spec.startswith(prefix):
                header = "h" in prefix
                return ParseIdxSpec(spec, prefix), header
        return [], False

    def HeaderMeta(header):
        return {"header": True} if header else None

    def LineMeta(header):
        return {"header": True} if header else None

    def WordLineMeta(li, header):
        if not li and not header:
            return None
        meta = {}
        if li:
            meta["lineskip"] = li
        if header:
            meta["header"] = True
        return meta

    m = re.search(r'^h(m?[rgbycpkt])?(f[0-9]+)?((?:ld|ul|st|it)+)?$', k)
    if m and (m.group(1) or m.group(2) or m.group(3)):
        meta = {"header": True}
        if m.group(1):
            if m.group(1)[0] == "m":
                linecolor.insert(0, [0, linecolors[m.group(1)[1:]], False, meta])
            else:
                linecolor.insert(0, [0, fontcolor[m.group(1)], True, meta])
        if m.group(2):
            linefsize.append([0, m.group(2)[1:], meta])
        if m.group(3):
            for si in range(0, len(m.group(3)), 2):
                linefstyle.append([0, fontstyle[m.group(3)[si:si+2]], meta])

    m = re.search(r'^(m?[rgbycpkt])?(f[0-9]+)?((?:ld|ul|st|it)+)?$', k)
    if m and m.group(1):
        if m.group(1)[0] == "m":
            linecolor.insert(0, [0, linecolors[m.group(1)[1:]], False])
        else:
            linecolor.insert(0, [0, fontcolor[m.group(1)], True])
        if m.group(2):
            linefsize.append([0, m.group(2)[1:]])
        if m.group(3):
            for si in range(0, len(m.group(3)), 2):
                linefstyle.append([0, fontstyle[m.group(3)[si:si+2]]])
    elif m and m.group(2):
        linefsize.append([0, m.group(2)[1:]])
        if m.group(3):
            for si in range(0, len(m.group(3)), 2):
                linefstyle.append([0, fontstyle[m.group(3)[si:si+2]]])
    elif m and m.group(3):
        for si in range(0, len(m.group(3)), 2):
            linefstyle.append([0, fontstyle[m.group(3)[si:si+2]]])

    line_selector = r'(?:(?:E?hl)|(?:E?h)|(?:E?l))(?:[0-9]+|\[[0-9,\-]+\])'

    m = re.search(r'(%s)?(m?[rgbycpkt])?(f[0-9]+)?((?:ld|ul|st|it)+)?' % line_selector, k)
    if m.group(1):
        lineidx, header = ParseLineIdxSpec(m.group(1))
        for li in lineidx:
            if m.group(4):
                for si in range(0, len(m.group(4)), 2):
                    entry = [li, fontstyle[m.group(4)[si:si+2]]]
                    meta = LineMeta(header)
                    if meta:
                        entry.append(meta)
                    linefstyle.append(entry)
            if m.group(3):
                entry = [li, m.group(3)[1:]]
                meta = LineMeta(header)
                if meta:
                    entry.append(meta)
                linefsize.append(entry)
            if m.group(2):
                if m.group(2)[0] == "m":
                    entry = [li, linecolors[m.group(2)[1:]], False]
                else:
                    entry = [li, fontcolor[m.group(2)], True]
                meta = HeaderMeta(header)
                if meta:
                    entry.append(meta)
                linecolor.append(entry)

    m = re.search(
        r'^(%s)'
        r'((?:(?:f[maed])|(?:f[0-9]+)|(?:ld|ul|st|it))+)$' % line_selector,
        k,
    )
    if m and m.group(1):
        suffix = m.group(2)
        if re.search(r"f[maed]", suffix):
            lineidx, header = ParseLineIdxSpec(m.group(1))
            parsed_font = None
            parsed_size = None
            parsed_styles = []
            while suffix:
                if suffix[:2] in fontface:
                    parsed_font = suffix[:2]
                    suffix = suffix[2:]
                    continue
                size_match = re.match(r"f([0-9]+)", suffix)
                if size_match:
                    parsed_size = size_match.group(1)
                    suffix = suffix[len(size_match.group(0)):]
                    continue
                if suffix[:2] in fontstyle:
                    parsed_styles.append(suffix[:2])
                    suffix = suffix[2:]
                    continue
                break
            for li in lineidx:
                if parsed_font:
                    entry = [li, fontface[parsed_font]]
                    meta = LineMeta(header)
                    if meta:
                        entry.append(meta)
                    if entry not in linefont:
                        linefont.append(entry)
                if parsed_size:
                    entry = [li, parsed_size]
                    meta = LineMeta(header)
                    if meta:
                        entry.append(meta)
                    if entry not in linefsize:
                        linefsize.append(entry)
                for style_token in parsed_styles:
                    entry = [li, fontstyle[style_token]]
                    meta = LineMeta(header)
                    if meta:
                        entry.append(meta)
                    if entry not in linefstyle:
                        linefstyle.append(entry)

    m = re.search(r'(%s)date' % line_selector, k)
    if m and m.group(1):
        lineidx, header = ParseLineIdxSpec(m.group(1))
        for li in lineidx:
            entry = [li, True]
            meta = LineMeta(header)
            if meta:
                entry.append(meta)
            linedate.append(entry)

    m = re.fullmatch(
        r'(%s)?((?:E?w)(?:[0-9]+|\[[0-9,\-]+\]))([rgbycpkt])?'
        r'((?:f[maed]|f[0-9]+|ld|ul|st|it)*)' % line_selector, k)
    if m:
        header = False
        if m.group(1):
            lineidx, header = ParseLineIdxSpec(m.group(1))
        else:
            lineidx = [None]
        wprefix = "Ew" if m.group(2).startswith("Ew") else "w"
        wordidx = ParseIdxSpec(m.group(2), wprefix)
        for li in lineidx:
            lmeta = WordLineMeta(li, header)
            for wi in wordidx:
                if m.group(3):
                    wordcolor.append([wi, fontcolor[m.group(3)], lmeta])
                for suffix in re.findall(r'f[maed]|f[0-9]+|ld|ul|st|it', m.group(4)):
                    if suffix in fontface:
                        if wordfont is not None:
                            wordfont.append([wi, fontface[suffix], lmeta])
                    elif suffix.startswith('f'):
                        wordfsize.append([wi, suffix[1:], lmeta])
                    else:
                        wordfstyle.append([wi, fontstyle[suffix], lmeta])

    m = re.search(r'(sym(?:[0-9]+)|sym(?:\[[0-9,]+\]))?([rgbycpkt])?(f[0-9]+)?', k)
    if m.group(1):
        if m.group(1).count("[") == 1 and m.group(1).count("]"):
            nm = re.findall('([0-9]+)(?:,?)', m.group(1))
            for i in nm:
                if m.group(2):
                    symbcolor.append([int(i), fontcolor[m.group(2)]])
                if m.group(3):
                    symbsize.append([int(i), m.group(3)[1:]])
        else:
            if m.group(2):
                symbcolor.append([int(m.group(1)[3:]), fontcolor[m.group(2)]])
            if m.group(3):
                symbsize.append([int(m.group(1)[3:]), m.group(3)[1:]])

    if k == "sgstart":
        sgcolor.append("s")
    elif k == "sgend":
        sgcolor.append("e")

    m = re.search(r'(sg([rgbycpwkt])(-?[0-9]+)?([sdtl](?!tart))?(start|end)?([\'\"](.*)[\'\"])?)?', k)
    if m.group(1):
        ckey = m.group(2)
        cval = subgraphcolors[ckey]

        if m.group(3) and cval:
            delta = int(m.group(3))
            mhex = re.match(r"^#([0-9A-Fa-f]{6})([0-9A-Fa-f]{2})?$", cval)
            if mhex:
                rgb = mhex.group(1)
                alpha = mhex.group(2) if mhex.group(2) else ""
                channels = [int(rgb[0:2], 16), int(rgb[2:4], 16), int(rgb[4:6], 16)]
                shifted = [min(255, max(0, ch + delta)) for ch in channels]
                cval = "#%02x%02x%02x%s" % (shifted[0], shifted[1], shifted[2], alpha)

        sgcolor.append(cval)
        if m.group(5) == "start":
            sgcolor[0] = "s" + sgcolor[0]
        elif m.group(5) == "end":
            sgcolor[0] = "e" + sgcolor[0]
        if m.group(4):
            sgstyle.append(edgestyles[m.group(4)])
            if not sgcolor[0]:
                sgcolor[0] = bgcolor
        if m.group(7):
            sgtitle.append(m.group(7))

    m = re.search('((arr[0-9]+)?([rgbycp])?(t[0-9]+)?(start|end)([\'\"].*[\'\"])?)?', k)
    if m.group(1):
        if m.group(5) == "start":
            penwidth = 3 if not m.group(4) else int(m.group(4)[1:])
            arrcolor = arrcolors["d"] if not m.group(3) else arrcolors[m.group(3)]
            arrlabel = "xlabel=<<FONT COLOR=\"%s\">%s</FONT>> " % (fontcolor['r'], m.group(6).strip().strip("\'\"")) if m.group(6) else ""
            arrlines.append([m.group(2)[3:], [tonode], "[dir=\"forward\" arrowtail=\"none\" arrowhead=\"vee\" arrowsize=\"2\" style=\"dashed\" constraint=\"false\" color=\"%s\" arrowsize=\"%f\" penwidth=\"%i\" %s]" % (arrcolor, math.sqrt(penwidth / 2), penwidth, arrlabel.replace(';', '<BR/>'))])
        elif m.group(5) == "end":
            arrend.update({m.group(2)[3:]: tonode})

    m = re.search('(edg)?([rgbycp])?(t[0-9]+)?([sdtl])?([amovx])?([\'\"].*[\'\"])?([he])?', k)
    if m.group(1):
        if m.group(2):
            edgecolor.append("%s" % (edgecolors[m.group(2)]))
        if m.group(3):
            edgethick.append("arrowsize=\"%f\" penwidth=\"%i\"" % (math.sqrt(int(m.group(3)[1:]) / 2), int(m.group(3)[1:])))
        elif not m.group(3):
            edgethick.append("arrowsize=\"%f\" penwidth=\"%i\"" % (math.sqrt(5 / 2), 5))
        if m.group(4):
            edgestyle.append("style=\"%s\"" % (edgestyles[m.group(4)]))
        if m.group(5):
            edgend.append("arrowhead=\"%s\"" % (edgeends[m.group(5)]))
        if m.group(7) and m.group(6):
            edgelabeltype = m.group(7)
            if edgelabeltype == 'h':
                edglabel.append("labelfloat=\"true\" labeldistance=\"6\" headlabel=<<FONT COLOR=\"%s\">%s</FONT>>" % (fontcolor['r'], m.group(6).strip().strip("\"").replace(';', '<BR/>')))
            elif edgelabeltype == 'e':
                edglabel.append("labelfloat=\"true\" labeldistance=\"6\" taillabel=<<FONT COLOR=\"%s\">%s</FONT>>" % (fontcolor['r'], m.group(6).strip().strip("\"").replace(';', '<BR/>')))
        elif m.group(6):
            edglabel.append("label=<<FONT COLOR=\"%s\">%s</FONT>>" % (fontcolor['r'], m.group(6).strip().strip("\"").replace(';', '<BR/>')))


def NormalizeAttributeTokens(tokens):
    normalized = []
    index = 0
    linefont_pattern = re.compile(
        r'^((?:E?l)(?:[0-9]+|\[[0-9,\-]+\]))'
        r'((?:(?:f[maed])|(?:ld|ul|st|it))+)$'
    )

    def NormalizeFontSizeAlias(token):
        if "=" in token:
            return token
        match = re.match(r"^(?:fs|fontsize)([0-9]+)$", token)
        if match:
            return "f%s" % match.group(1)
        return token

    while index < len(tokens):
        token = NormalizeFontSizeAlias(tokens[index])
        if (
            index + 1 < len(tokens)
            and linefont_pattern.match(token)
            and re.match(r"^f[0-9]+$", tokens[index + 1])
        ):
            normalized.append(token + tokens[index + 1])
            index += 2
            continue
        normalized.append(token)
        index += 1

    return normalized


def ApplyNodeAttributeTokens(
    tokens,
    tonode,
    state,
    labelhtml,
    arrlines,
    arrend,
    resolve_color_node_type_token,
    resolve_symbol_names,
    gen_img_path,
    symbol_map,
    tmpdir,
    tempfile_module,
    subprocess_module,
    bgcolor,
):
    dood_count = 0
    fontnames = {
        "fontcomic": font["comic"],
        "fontmono": font["mono"],
        "fontdefault": font["comic"],
        "fontsans": "Dejavu Sans",
        "fontserif": "Dejavu Serif",
    }

    for token in NormalizeAttributeTokens(tokens):
        if token == "textleft":
            continue
        if token == "sgno":
            state.child_subgraphs = False
            continue
        if token in fontnames:
            state.fontname = fontnames[token]
            continue
        keyval_match = re.match(r"([^=]+)=(.*)", token)
        if keyval_match:
            key = keyval_match.group(1)
            arrow_option = re.fullmatch(r'arr([0-9]+)?_(route|style)', key)
            if arrow_option:
                number, option = arrow_option.groups()
                parse = ParseArrowRoute if option == 'route' else ParseArrowStyle
                value = parse(keyval_match.group(2).strip().strip("\"'"))
                if number:
                    settings = state.arr_routes if option == 'route' else state.arr_styles
                    settings[number] = value
                else:
                    setattr(state, 'arr_' + option, value)
                continue
        if keyval_match and keyval_match.group(1) in {"bg", "bgcolor", "fg", "fgcolor", "bc", "bw", "bs", "subgraph", "sgmargin", "sgm", "sgtitle", "hr_style", "edge_weight", "edgw"}:
            key = keyval_match.group(1)
            value = keyval_match.group(2).strip().strip("\"'")
            if key in {"bg", "bgcolor"}:
                state.bgcolor = ResolveNodeColorValue(value, nodetype)
            elif key in {"fg", "fgcolor"}:
                state.fgcolor = ResolveGraphvizColorShade(value)
            elif key == "sgtitle":
                state.sgtitlebg = ResolveSubgraphTitleColor(value)
            elif key in {"edge_weight", "edgw"}:
                state.edgeweight = ParseEdgeWeight(value, key)
            elif key == "bc":
                state.bordercolor = ResolveNodeColorValue(value, nodetype)
            elif key == "bw":
                state.borderwidth = value
            elif key == "bs":
                state.borderstyle = value
            elif key == "hr_style":
                value = value.lower()
                if value not in {"solid", "dashed", "dotted"}:
                    raise ValueError("hr_style must be solid, dashed, or dotted")
                state.hr_style = value
            elif key == "subgraph":
                state.child_subgraphs = value.lower() not in {"0", "false", "no", "off"}
            else:
                state.sgmargin = value
            continue

        resolved_ntype = resolve_color_node_type_token(token)
        if resolved_ntype and resolved_ntype not in {"verbatim", "verbat", "draw"}:
            state.ntype = resolved_ntype
        else:
            ParseAttributeLine(
                token,
                tonode,
                bgcolor,
                state.wordcolor,
                state.wordfsize,
                state.wordfstyle,
                state.linecolor,
                state.linefsize,
                state.linefstyle,
                state.linefont,
                arrlines,
                arrend,
                state.sgcolor,
                state.sgtitle,
                state.sgstyle,
                state.edgecolor,
                state.edgestyle,
                state.edgend,
                state.edgethick,
                state.edglabel,
                state.symbcolor,
                state.symbsize,
                state.linedate,
                wordfont=state.wordfont,
            )

        image_match = re.match(r"^(%s)[=:](.+)$" % IMAGE_TRANSFORM_KEY_PATTERN, token)
        if image_match:
            image_key, image_spec = image_match.groups()
            if IsImageTransformKey(image_key) or '|' in image_spec:
                image_path = RenderTransformedImage(
                    image_spec.strip(),
                    image_key,
                    gen_img_path,
                    tmpdir,
                    tempfile_module,
                )
            else:
                image_path = gen_img_path(image_spec.strip())
            if state.embedded_image_count == 0:
                image_cell = "</TD></TR><TR><TD"
            else:
                image_cell = "</TD><TD"
            image_cell += (
                " COLSPAN=\"1\" CELLPADDING=\"0\" BORDER=\"0\"><IMG SRC=\""
                + image_path
                + "\"/>"
            )
            labelhtml.insert(len(labelhtml) - 1, image_cell)
            state.embedded_image_count += 1
            if state.ntype in {"", "def"}:
                state.ntype = "imgil"
            continue

        if token.find("=") <= 0:
            continue

        match = re.match(r"([\W\w]*)(?:=)(.*)", token)
        tokval = [match.group(1), match.group(2)]
        if tokval[0] in {"bg", "bgcolor"}:
            state.bgcolor = ResolveNodeColorValue(tokval[1].strip().strip("\"'"), nodetype)
        elif tokval[0] in {"fg", "fgcolor"}:
            state.fgcolor = ResolveGraphvizColorShade(tokval[1].strip().strip("\"'"))
        elif tokval[0] == "sgtitle":
            state.sgtitlebg = ResolveSubgraphTitleColor(tokval[1].strip().strip("\"'"))
        elif tokval[0] in {"edge_weight", "edgw"}:
            state.edgeweight = ParseEdgeWeight(tokval[1].strip().strip("\"'"), tokval[0])
        elif tokval[0] == "bc":
            state.bordercolor = ResolveNodeColorValue(tokval[1].strip().strip("\"'"), nodetype)
        elif tokval[0] == "bw":
            state.borderwidth = tokval[1].strip().strip("\"'")
        elif tokval[0] == "bs":
            state.borderstyle = tokval[1].strip().strip("\"'")
        elif tokval[0] == "subgraph":
            state.child_subgraphs = tokval[1].strip().strip("\"'").lower() not in {"0", "false", "no", "off"}
        elif tokval[0] in {"sgmargin", "sgm"}:
            state.sgmargin = tokval[1].strip().strip("\"'")
        elif tokval[0] == "symb" and state.ntype != "imgil":
            state.symblist = resolve_symbol_names(tokval[1], symbol_map)
        elif tokval[0] == "dood":
            doodlist = tokval[1].split(":")
            if len(doodlist) > 1:
                tmpdir.append(tempfile_module.mkdtemp())
                exestring = "montage %s -geometry +3+0 -tile %dx -background Transparent %s/doodle.png" % (
                    " ".join(doodlist),
                    len(doodlist),
                    tmpdir[-1],
                )
                if subprocess_module.call(exestring, shell=True) == 0:
                    labelhtml.insert(
                        len(labelhtml) - 1,
                        "</TD></TR><TR><TD COLSPAN=\"1\" CELLPADDING=\"10\" BORDER=\"0\"><IMG SRC=\""
                        + "%s/doodle.png" % (tmpdir[-1])
                        + "\"/>",
                    )
            else:
                labelhtml.insert(
                    len(labelhtml) - 1,
                    "</TD></TR><TR><TD COLSPAN=\"1\" CELLPADDING=\"10\" BORDER=\"0\"><IMG SRC=\""
                    + gen_img_path(tokval[1])
                    + "\"/>",
                )
            dood_count += 1
            state.ntype = "dood"

    return dood_count
