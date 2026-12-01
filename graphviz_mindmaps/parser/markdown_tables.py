"""Merge explicit left/up continuation cells in Markdown pipe tables."""
from dataclasses import replace
import re


def PipeTableUpContent(source):
    """Return content before an unescaped, whitespace-separated trailing \\/."""
    marker = re.search(r'(?:^|[ \t]+)\\/[ \t]*$', source)
    return source[:marker.start()].rstrip() if marker else None


def MergePipeTableRows(table, body, separator):
    rows = [row for section in table.children for row in section.children]
    regions = {}
    previous = []
    for index, row in enumerate(rows):
        current = []
        cells = []
        for column, cell in enumerate(row.children):
            marker = cell.source.strip()
            if cell.continuation_up:
                if column >= len(previous):
                    raise body.error('table continuation \\/ needs a cell above it in the same column',
                                     cell.source_line)
                origin = previous[column]
                if cell.runs:
                    target = regions[origin][0]
                    if target.runs:
                        target.runs.append(replace(separator))
                    target.runs.extend(cell.runs)
            elif marker == '>':
                if not current:
                    raise body.error('table continuation > needs a cell to its left', cell.source_line)
                origin = current[-1]
            else:
                origin = (index, column)
                regions[origin] = [cell, index, column, 0]
                cells.append(cell)
            current.append(origin)
            region = regions[origin]
            region[1] = max(region[1], index)
            region[2] = max(region[2], column)
            region[3] += 1
        row.children = cells
        previous = current

    visible = {index for index, row in enumerate(rows) if row.children}
    for (start, column), (cell, end, last_column, count) in regions.items():
        height, width = end - start + 1, last_column - column + 1
        if height * width != count:
            raise body.error('merged table cells must form a rectangle; continue every covered column',
                             cell.source_line)
        cell.rowspan = (height if len(visible) == len(rows) else
                        sum(start <= index <= end for index in visible))
        cell.colspan = width
    # Graphviz does not accept an empty TR. Rows containing only continuation
    # markers have no new content, so collapse them and shorten spans above.
    for section in table.children:
        section.children = [row for row in section.children if row.children]
