"""ACA3 fixed-record column transforms, expressed only as checked data."""

from .core import BLOCK, require

FIELDS = 4
MODES = ("raw", "split", "delta", "xor", "delta2", "word")
MAX_FIELDS = 16


def compile_fields(op):
    require(
        type(op) is dict
        and op.keys() in ({"op", "fields"}, {"op", "fields", "offset"})
        and op["op"] == "fields",
        "Expected field layout",
    )
    offset = op.get("offset", 0)
    require(type(offset) is int and 0 <= offset <= 255, "Invalid block prefix")
    schema = op["fields"]
    require(type(schema) is list and 1 <= len(schema) <= MAX_FIELDS, "Expected 1 to 16 fields")
    spec = bytearray([FIELDS, offset, len(schema)])
    for i, field in enumerate(schema):
        require(
            type(field) is dict
            and {"width", "mode"} <= field.keys() <= {"width", "mode", "base", "lag"},
            "Expected field width and mode",
        )
        width = field["width"]
        require(type(width) is int and 1 <= width <= 8, "Field widths must be 1 to 8")
        require(field["mode"] in MODES, "Unknown field transform")
        base = 0
        if "base" in field:
            index = field["base"]
            require(
                type(index) is int and 0 <= index < i and schema[index]["width"] == width,
                "Expected an earlier field of equal width",
            )
            base = index + 1
        lag = field.get("lag", 1)
        require(
            type(lag) is int
            and 1 <= lag <= 65535
            and (lag == 1 or field["mode"] not in ("raw", "split")),
            "Invalid prediction distance",
        )
        spec.extend([width, MODES.index(field["mode"]), base, lag & 255, lag >> 8])
    return bytes(spec)


def parse_fields(code):
    require(
        3 <= len(code) <= 83
        and code[0] == FIELDS
        and 1 <= code[2] <= MAX_FIELDS
        and len(code) == 3 + 5 * code[2],
        "Invalid column layout",
    )
    spec = code[3:]
    for i in range(0, len(spec), 5):
        lag = spec[i + 3] + 256 * spec[i + 4]
        require(lag and (lag == 1 or spec[i + 1] >= 2), "Invalid column lag")
        width, mode, base = spec[i : i + 3]
        require(1 <= width <= 8 and mode < len(MODES), "Unknown column operation")
        require(
            not base or (base <= i // 5 and spec[(base - 1) * 5] == width),
            "Invalid column reference",
        )
    return code[1], spec


def _python(body, spec, stride, reverse):
    """Reference implementation. Only unsigned byte/word operations are used."""
    rows = len(body) // stride
    out = bytearray(len(body))
    starts = []
    col = 0
    for i in range(0, len(spec), 5):
        lag = spec[i + 3] + 256 * spec[i + 4]
        width, mode, base = spec[i : i + 3]
        ref = starts[base - 1] if base else None
        starts.append(col)
        start = col * rows
        if mode in (0, 1) and ref is None:
            for j in range(width):
                flat = (
                    slice(start + j, start + width * rows, width)
                    if not mode
                    else slice(start + j * rows, start + (j + 1) * rows)
                )
                table = slice(col + j, None, stride)
                if reverse:
                    out[table] = body[flat]
                else:
                    out[flat] = body[table]
        else:
            h1 = bytearray(min(rows, lag) * width)
            h2 = bytearray(len(h1))
            table = out if reverse else body
            for row in range(rows):
                carry = 0
                slot = (row % lag) * width
                pos = row * stride
                for j in range(width):
                    p = start + (row * width + j if mode == 0 else j * rows + row)
                    q = pos + col + j
                    basebyte = table[pos + ref + j] if ref is not None else 0
                    x = body[p] if reverse else (body[q] - basebyte) & 255
                    idx = slot + j
                    if mode == 3:
                        y = x ^ h1[idx]
                    elif mode in (2, 4, 5):
                        pred = h1[idx] if mode != 4 else 2 * h1[idx] - h2[idx]
                        value = (x + pred if reverse else x - pred) + carry
                        y = value & 255
                        if mode == 5:
                            carry = value // 256
                    else:
                        y = x
                    h2[idx], h1[idx] = h1[idx], y if reverse else x
                    if reverse:
                        out[q] = (y + basebyte) & 255
                    else:
                        out[p] = y
        col += width
    return bytes(out)


def apply_fields(data, layout, reverse, kernels):
    prefix, spec = layout
    stride = sum(spec[::5])
    require(len(data) <= BLOCK and 1 <= stride <= 128, "Invalid field block")
    if len(data) < prefix + stride:
        return data
    end = prefix + ((len(data) - prefix) // stride) * stride
    body = data[prefix:end]
    if hasattr(kernels, "fields"):
        transformed = kernels.fields(body, spec, reverse)
    else:
        transformed = _python(body, spec, stride, reverse)
    return data[:prefix] + transformed + data[end:]
