"""Merge explicit upward continuation cells in Markdown pipe tables."""


def MergePipeTableRows(table, body):
    rows = [row for section in table.children for row in section.children]
    previous = {}
    origins = []
    for index, row in enumerate(rows):
        cells = []
        for column, cell in enumerate(row.children):
            if cell.source.strip() == r'\/':
                if column not in previous:
                    raise body.error('table continuation \\/ needs a cell above it in the same column',
                                     cell.source_line)
                previous[column].rowspan += 1
            else:
                previous[column] = cell
                origins.append((index, cell))
                cells.append(cell)
        row.children = cells
    visible = {index for index, row in enumerate(rows) if row.children}
    if len(visible) != len(rows):
        for start, cell in origins:
            cell.rowspan = sum(start <= index < start + cell.rowspan for index in visible)
    # Graphviz does not accept an empty TR; collapse fully continued rows.
    for section in table.children:
        section.children = [row for row in section.children if row.children]
