"""Write a numeric XY table to an Excel workbook using the CAE Python runtime."""
import math
import os
from functools import lru_cache
from itertools import chain, islice
from pathlib import Path
from tempfile import NamedTemporaryFile
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZIP_DEFLATED


def grid_rows(points, interval):
    """Yield (X, Y, step time) at signed grid crossings in acquisition order."""
    if not math.isfinite(interval) or interval <= 0:
        raise ValueError("X interval must be positive and finite.")

    def grid_coordinate(x):
        q = x / interval
        if not math.isfinite(q) or abs(q) >= 2**52:
            raise ValueError("X interval is too small for these coordinates.")
        k = round(q)
        # Single-precision ODB values can fall just short of an exact grid tick.
        tolerance = min(1e-5, 1e-7 * max(1.0, abs(q)))
        return k if abs(q - k) <= tolerance else q

    t0, x0, y0 = points[0]
    q0 = grid_coordinate(x0)
    if q0 == round(q0):
        yield round(q0)*interval, y0, t0
    hold_start = None
    for t1, x1, y1 in points[1:]:
        q1 = grid_coordinate(x1)
        if q1 == q0:
            # A displacement hold can carry a changing reaction at the same X.
            if q1 == round(q1) and hold_start is None:
                hold_start = y0
        else:
            if hold_start is not None and y0 != hold_start:
                yield round(q0)*interval, y0, t0
            hold_start = None
            if q1 > q0:
                ticks = range(math.floor(q0)+1, math.floor(q1)+1)
            else:
                ticks = range(math.ceil(q0)-1, math.ceil(q1)-1, -1)
            if abs(ticks.stop - ticks.start) > 1048575:
                raise ValueError("Too many samples for one Excel sheet. Increase the X interval.")
            for tick in ticks:
                x = tick * interval
                fraction = min(1.0, max(0.0, (x-x0)/(x1-x0)))
                yield x, y0 + fraction*(y1-y0), t0 + fraction*(t1-t0)
        t0, x0, y0, q0 = t1, x1, y1, q1
    if hold_start is not None and y0 != hold_start:
        yield round(q0)*interval, y0, t0


_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_DOC = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PKG = "http://schemas.openxmlformats.org/package/2006/relationships"


@lru_cache(maxsize=16384)
def _column_name(index):
    letters = ""
    while index:
        index, remainder = divmod(index - 1, 26)
        letters = chr(65 + remainder) + letters
    return letters


def _sheet(book, number, rows, widths=()):
    with book.open("xl/worksheets/sheet%d.xml" % number, "w") as stream:
        stream.write(('<worksheet xmlns="%s">' % _MAIN).encode())
        if widths:
            stream.write(b'<cols>')
            for i, width in enumerate(widths, 1):
                stream.write(('<col min="%d" max="%d" width="%d" customWidth="1"/>' % (i, i, width)).encode())
            stream.write(b'</cols>')
        stream.write(b'<sheetData>')
        count = 0
        for count, row in enumerate(rows, 1):
            if count > 1048576:
                raise ValueError("Too many samples for one Excel sheet. Increase the X interval.")
            cells = []
            for index, value in enumerate(row, 1):
                if value is None:
                    continue
                ref = _column_name(index) + str(count)
                if isinstance(value, str):
                    cells.append('<c r="%s" t="inlineStr"><is><t>%s</t></is></c>' %
                                 (ref, escape(value)))
                else:
                    cells.append('<c r="%s"><v>%s</v></c>' % (ref, value))
            stream.write(('<row r="%d">%s</row>' % (count, "".join(cells))).encode())
        stream.write(b'</sheetData></worksheet>')
    return count


def write_workbook(filename, header, rows, metadata, transpose=False):
    if not filename.strip():
        raise ValueError("Choose an Excel output file.")
    path = Path(filename).expanduser().absolute()
    if not path.suffix:
        path = path.with_suffix(".xlsx")
    if path.suffix.lower() != ".xlsx":
        raise ValueError("Choose a filename ending in .xlsx.")
    with NamedTemporaryFile(dir=path.parent, suffix=".xlsx", delete=False) as tmp:
        temporary = Path(tmp.name)
    try:
        with ZipFile(temporary, "w", ZIP_DEFLATED) as book:
            book.writestr("[Content_Types].xml",
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                + "".join('<Override PartName="/xl/worksheets/sheet%d.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' % i for i in (1,2)) + '</Types>')
            book.writestr("_rels/.rels", '<Relationships xmlns="%s"><Relationship Id="rId1" Type="%s/officeDocument" Target="xl/workbook.xml"/></Relationships>' % (_PKG, _DOC))
            book.writestr("xl/workbook.xml", '<workbook xmlns="%s" xmlns:r="%s"><sheets>'
                          '<sheet name="Samples" sheetId="1" r:id="rId1"/>'
                          '<sheet name="Selection" sheetId="2" r:id="rId2"/></sheets></workbook>' % (_MAIN, _DOC))
            book.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="%s">' % _PKG
                          + "".join('<Relationship Id="rId%d" Type="%s/worksheet" Target="worksheets/sheet%d.xml"/>' % (i,_DOC,i) for i in (1,2)) + '</Relationships>')
            if transpose:
                # Column A holds labels. Excel has 16,384 columns per sheet.
                samples = list(islice(rows, 16384))
                count = len(samples)
                if count > 16383:
                    raise ValueError("Transposed output exceeds 16,383 samples. Use rows or increase the X interval.")
                _sheet(book, 1, zip(header, *samples), [min(100, max(len(h) for h in header)+2)])
            else:
                if len(header) > 16384:
                    raise ValueError("The column layout fits up to 8,192 X/Y pairs. Select fewer sets or use stacked rows.")
                count = _sheet(book, 1, chain([header], rows), [min(100, max(12, len(h)+2)) for h in header]) - 1
            if not count:
                raise ValueError("The curve crosses no multiples of this X interval. Use a smaller interval.")
            _sheet(book, 2, metadata)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return path, count
