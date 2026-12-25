# -*- coding: utf-8 -*-
"""
Zero-dependency pure-Python QR Code (Model 2, Versions 1..10, ECC Level L, Byte Mode)
SVG generator for local Bilibili QR login without sending login URLs to external services.
"""

from typing import List, Tuple

# (version): (total_codewords, ec_per_block, group1_blocks, group1_data, group2_blocks, group2_data, align_coords)
_VERSION_TABLE = {
    1:  (26,   7, 1, 19, 0, 0, []),
    2:  (44,  10, 1, 34, 0, 0, [6, 18]),
    3:  (70,  15, 1, 55, 0, 0, [6, 22]),
    4:  (100, 20, 1, 80, 0, 0, [6, 26]),
    5:  (134, 26, 1, 108, 0, 0, [6, 30]),
    6:  (172, 18, 2, 68, 0, 0, [6, 34]),
    7:  (196, 20, 2, 78, 0, 0, [6, 22, 38]),
    8:  (242, 24, 2, 97, 0, 0, [6, 24, 42]),
    9:  (292, 30, 2, 116, 0, 0, [6, 26, 46]),
    10: (346, 18, 2, 68, 2, 69, [6, 28, 50]),
}

# Precompute GF(256) exp/log tables with primitive polynomial 0x11d
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_x = 1
for _i in range(255):
    _GF_EXP[_i] = _x
    _GF_LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator(degree: int) -> List[int]:
    poly = [1]
    for i in range(degree):
        root = _GF_EXP[i]
        nxt = [0] * (len(poly) + 1)
        for j, c in enumerate(poly):
            nxt[j] ^= c
            nxt[j + 1] ^= _gf_mul(c, root)
        poly = nxt
    return poly


def _rs_encode(data: List[int], ec_len: int) -> List[int]:
    gen = _rs_generator(ec_len)
    rem = [0] * ec_len
    for b in data:
        factor = b ^ rem[0]
        rem = rem[1:] + [0]
        if factor != 0:
            for i in range(ec_len):
                rem[i] ^= _gf_mul(gen[i + 1], factor)
    return rem


def _choose_version(data_len: int) -> int:
    for v in range(1, 11):
        _, _, g1b, g1d, g2b, g2d, _ = _VERSION_TABLE[v]
        total_data = g1b * g1d + g2b * g2d
        count_bits = 8 if v <= 9 else 16
        overhead_bits = 4 + count_bits
        max_bytes = (total_data * 8 - overhead_bits) // 8
        if data_len <= max_bytes:
            return v
    raise ValueError(f"QR payload too long ({data_len} bytes)")


def _encode_codewords(payload: bytes, version: int) -> List[int]:
    _, ec_len, g1b, g1d, g2b, g2d, _ = _VERSION_TABLE[version]
    total_data = g1b * g1d + g2b * g2d
    bits: List[int] = []

    def push_bits(val: int, n: int) -> None:
        for i in range(n - 1, -1, -1):
            bits.append((val >> i) & 1)

    # Byte mode (0100)
    push_bits(0b0100, 4)
    push_bits(len(payload), 8 if version <= 9 else 16)
    for b in payload:
        push_bits(b, 8)

    # Terminator up to 4 zero bits
    cap_bits = total_data * 8
    term = min(4, cap_bits - len(bits))
    push_bits(0, term)

    # Pad to byte boundary
    while len(bits) % 8 != 0:
        bits.append(0)

    data_cw: List[int] = []
    for i in range(0, len(bits), 8):
        val = 0
        for j in range(8):
            val = (val << 1) | bits[i + j]
        data_cw.append(val)

    pad_bytes = (0xEC, 0x11)
    pi = 0
    while len(data_cw) < total_data:
        data_cw.append(pad_bytes[pi & 1])
        pi += 1

    # Split into blocks and compute RS ECC
    blocks: List[List[int]] = []
    ec_blocks: List[List[int]] = []
    pos = 0
    for _ in range(g1b):
        blk = data_cw[pos : pos + g1d]
        pos += g1d
        blocks.append(blk)
        ec_blocks.append(_rs_encode(blk, ec_len))
    for _ in range(g2b):
        blk = data_cw[pos : pos + g2d]
        pos += g2d
        blocks.append(blk)
        ec_blocks.append(_rs_encode(blk, ec_len))

    # Interleave data codewords, then EC codewords
    out: List[int] = []
    max_d = max(len(b) for b in blocks)
    for i in range(max_d):
        for b in blocks:
            if i < len(b):
                out.append(b[i])
    for i in range(ec_len):
        for eb in ec_blocks:
            out.append(eb[i])
    return out


def _format_bits(mask: int) -> int:
    # ECC Level L = 01
    data = (0b01 << 3) | (mask & 0x7)
    rem = data << 10
    for i in range(14, 9, -1):
        if (rem >> i) & 1:
            rem ^= 0x537 << (i - 10)
    return ((data << 10) | rem) ^ 0x5412


def _version_bits(version: int) -> int:
    rem = version << 12
    for i in range(17, 11, -1):
        if (rem >> i) & 1:
            rem ^= 0x1F25 << (i - 12)
    return (version << 12) | rem


def _build_base_matrix(version: int) -> Tuple[List[List[int]], List[List[bool]]]:
    size = 17 + 4 * version
    mat = [[0] * size for _ in range(size)]
    func = [[False] * size for _ in range(size)]

    def set_func(r: int, c: int, val: int) -> None:
        if 0 <= r < size and 0 <= c < size:
            mat[r][c] = val
            func[r][c] = True

    def place_finder(r0: int, c0: int) -> None:
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = r0 + dr, c0 + dc
                if 0 <= r < size and 0 <= c < size:
                    in_outer = 0 <= dr <= 6 and 0 <= dc <= 6
                    on_border = dr in (0, 6) or dc in (0, 6)
                    in_center = 2 <= dr <= 4 and 2 <= dc <= 4
                    set_func(r, c, 1 if (in_outer and (on_border or in_center)) else 0)

    place_finder(0, 0)
    place_finder(0, size - 7)
    place_finder(size - 7, 0)

    # Timing patterns
    for i in range(8, size - 8):
        val = 1 if i % 2 == 0 else 0
        set_func(6, i, val)
        set_func(i, 6, val)

    # Alignment patterns (skip only the 3 corners overlapping finder patterns)
    coords = _VERSION_TABLE[version][6]
    if coords:
        first_c, last_c = coords[0], coords[-1]
        for r0 in coords:
            for c0 in coords:
                if (r0, c0) in ((first_c, first_c), (first_c, last_c), (last_c, first_c)):
                    continue
                for dr in range(-2, 3):
                    for dc in range(-2, 3):
                        val = 1 if max(abs(dr), abs(dc)) in (0, 2) else 0
                        set_func(r0 + dr, c0 + dc, val)

    # Dark module
    set_func(size - 8, 8, 1)

    # Reserve format info areas
    for i in range(9):
        if i != 6:
            set_func(8, i, 0)
            set_func(i, 8, 0)
    for i in range(8):
        set_func(8, size - 1 - i, 0)
    for i in range(7):
        set_func(size - 1 - i, 8, 0)

    # Version info for v >= 7
    if version >= 7:
        vbits = _version_bits(version)
        for i in range(18):
            bit = (vbits >> i) & 1
            a = size - 11 + (i % 3)
            b = i // 3
            set_func(a, b, bit)
            set_func(b, a, bit)

    return mat, func


def _place_data(mat: List[List[int]], func: List[List[bool]], codewords: List[int]) -> None:
    size = len(mat)
    bits: List[int] = []
    for cw in codewords:
        for i in range(7, -1, -1):
            bits.append((cw >> i) & 1)

    bi = 0
    up = True
    col = size - 1
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if up else range(size)
        for r in rows:
            for c in (col, col - 1):
                if not func[r][c]:
                    mat[r][c] = bits[bi] if bi < len(bits) else 0
                    bi += 1
        up = not up
        col -= 2


def _apply_format(mat: List[List[int]], mask: int) -> None:
    size = len(mat)
    fb = _format_bits(mask)
    # Bit 0 is LSB, bit 14 is MSB
    c1 = [(8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5), (8, 7), (8, 8),
          (7, 8), (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8)]
    c2 = [(size - 1, 8), (size - 2, 8), (size - 3, 8), (size - 4, 8),
          (size - 5, 8), (size - 6, 8), (size - 7, 8),
          (8, size - 8), (8, size - 7), (8, size - 6), (8, size - 5),
          (8, size - 4), (8, size - 3), (8, size - 2), (8, size - 1)]
    for i in range(15):
        bit = (fb >> (14 - i)) & 1
        r1, col1 = c1[i]
        r2, col2 = c2[i]
        mat[r1][col1] = bit
        mat[r2][col2] = bit


def _mask_cond(mask: int, r: int, c: int) -> bool:
    if mask == 0:
        return (r + c) % 2 == 0
    if mask == 1:
        return r % 2 == 0
    if mask == 2:
        return c % 3 == 0
    if mask == 3:
        return (r + c) % 3 == 0
    if mask == 4:
        return ((r // 2) + (c // 3)) % 2 == 0
    if mask == 5:
        return ((r * c) % 2) + ((r * c) % 3) == 0
    if mask == 6:
        return (((r * c) % 2) + ((r * c) % 3)) % 2 == 0
    return (((r + c) % 2) + ((r * c) % 3)) % 2 == 0


def _penalty(mat: List[List[int]]) -> int:
    size = len(mat)
    score = 0
    # Rule 1: 5+ consecutive same-color modules in row/col
    for r in range(size):
        run = 1
        for c in range(1, size):
            if mat[r][c] == mat[r][c - 1]:
                run += 1
            else:
                if run >= 5:
                    score += run - 2
                run = 1
        if run >= 5:
            score += run - 2
    for c in range(size):
        run = 1
        for r in range(1, size):
            if mat[r][c] == mat[r - 1][c]:
                run += 1
            else:
                if run >= 5:
                    score += run - 2
                run = 1
        if run >= 5:
            score += run - 2
    # Rule 2: 2x2 blocks
    for r in range(size - 1):
        for c in range(size - 1):
            v = mat[r][c]
            if v == mat[r][c + 1] == mat[r + 1][c] == mat[r + 1][c + 1]:
                score += 3
    # Rule 3: finder-like patterns 1:1:3:1:1 with 4 light modules on either side
    p1 = [1, 0, 1, 1, 1, 0, 1, 0, 0, 0, 0]
    p2 = [0, 0, 0, 0, 1, 0, 1, 1, 1, 0, 1]
    for r in range(size):
        row = mat[r]
        for c in range(size - 10):
            sl = row[c : c + 11]
            if sl == p1 or sl == p2:
                score += 40
    for c in range(size):
        col = [mat[r][c] for r in range(size)]
        for r in range(size - 10):
            sl = col[r : r + 11]
            if sl == p1 or sl == p2:
                score += 40
    # Rule 4: balance
    dark = sum(sum(row) for row in mat)
    total = size * size
    pct = (dark * 100) // total
    score += (abs(pct - 50) // 5) * 10
    return score


def encode_qr_matrix(text: str) -> List[List[int]]:
    payload = text.encode("utf-8")
    version = _choose_version(len(payload))
    codewords = _encode_codewords(payload, version)
    base, func = _build_base_matrix(version)
    _place_data(base, func, codewords)

    size = len(base)
    best_mat = None
    best_score = 10**9
    for mask in range(8):
        cand = [row[:] for row in base]
        for r in range(size):
            for c in range(size):
                if not func[r][c] and _mask_cond(mask, r, c):
                    cand[r][c] ^= 1
        _apply_format(cand, mask)
        sc = _penalty(cand)
        if sc < best_score:
            best_score = sc
            best_mat = cand
    return best_mat  # type: ignore[return-value]


def make_qr_svg(text: str, quiet: int = 4) -> str:
    mat = encode_qr_matrix(text)
    size = len(mat)
    vb = size + quiet * 2
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vb} {vb}" shape-rendering="crispEdges">',
        f'<rect width="{vb}" height="{vb}" fill="#ffffff"/>',
        '<path fill="#0f172a" d="',
    ]
    d_cmds: List[str] = []
    for r, row in enumerate(mat):
        y = r + quiet
        c = 0
        while c < size:
            if row[c]:
                start = c
                while c < size and row[c]:
                    c += 1
                w = c - start
                d_cmds.append(f"M{start + quiet} {y}h{w}v1h-{w}z")
            else:
                c += 1
    parts.append("".join(d_cmds))
    parts.append('"/></svg>')
    return "".join(parts)
