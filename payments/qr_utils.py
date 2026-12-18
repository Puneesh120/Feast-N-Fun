"""
Pure-Python ISO/IEC 18004 QR Code SVG Generator (Versions 1-6, Error Correction Level M).
Generates clean, crisp, offline-ready SVG QR codes for UPI payment URIs without external dependencies.
"""

# GF(256) exp/log tables using primitive polynomial 0x11D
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


def _rs_generator_poly(degree: int) -> list[int]:
    poly = [1]
    for i in range(degree):
        new_poly = [0] * (len(poly) + 1)
        factor = _GF_EXP[i]
        for j, coef in enumerate(poly):
            new_poly[j] ^= coef
            new_poly[j + 1] ^= _gf_mul(coef, factor)
        poly = new_poly
    return poly


def _rs_encode(data: list[int], ec_count: int) -> list[int]:
    gen = _rs_generator_poly(ec_count)
    res = list(data) + [0] * ec_count
    for i in range(len(data)):
        coef = res[i]
        if coef != 0:
            for j in range(1, len(gen)):
                res[i + j] ^= _gf_mul(gen[j], coef)
    return res[len(data):]


# Version table for EC Level M: (size, total_data_cw, ec_per_block, num_blocks, align_centers, remainder_bits)
_VERSION_SPECS_M = {
    1: (21, 16, 10, 1, [], 0),
    2: (25, 28, 16, 1, [6, 18], 7),
    3: (29, 44, 26, 1, [6, 22], 7),
    4: (33, 64, 18, 2, [6, 26], 7),
    5: (37, 86, 24, 2, [6, 30], 7),
    6: (41, 108, 16, 4, [6, 34], 7),
}


def _choose_version(byte_len: int) -> int:
    # Overhead: 4 bits mode + 8 bits length + 4 bits terminator -> max bytes = total_data_cw - 2
    for ver, (_, data_cw, _, _, _, _) in _VERSION_SPECS_M.items():
        if byte_len <= data_cw - 2:
            return ver
    raise ValueError(f"Payload too long ({byte_len} bytes) for QR Version 1-6 Level M.")


def _encode_data_bits(payload_bytes: bytes, total_data_cw: int) -> list[int]:
    bits = []

    def append_bits(val: int, length: int):
        for shift in range(length - 1, -1, -1):
            bits.append((val >> shift) & 1)

    # Byte mode indicator (0100) + 8-bit char count
    append_bits(0b0100, 4)
    append_bits(len(payload_bytes), 8)
    for b in payload_bytes:
        append_bits(b, 8)

    capacity_bits = total_data_cw * 8
    # Terminator (up to 4 zero bits)
    term_len = min(4, capacity_bits - len(bits))
    bits.extend([0] * term_len)

    # Pad to byte boundary
    while len(bits) % 8 != 0:
        bits.append(0)

    # Convert to bytes
    codewords = []
    for i in range(0, len(bits), 8):
        byte_val = 0
        for j in range(8):
            byte_val = (byte_val << 1) | bits[i + j]
        codewords.append(byte_val)

    # Pad codewords alternating 0xEC, 0x11
    pad_bytes = (0xEC, 0x11)
    idx = 0
    while len(codewords) < total_data_cw:
        codewords.append(pad_bytes[idx % 2])
        idx += 1

    return codewords


def _build_codeword_stream(payload_bytes: bytes, version: int) -> list[int]:
    _, total_data_cw, ec_per_block, num_blocks, _, remainder_bits = _VERSION_SPECS_M[version]
    data_codewords = _encode_data_bits(payload_bytes, total_data_cw)

    block_size = total_data_cw // num_blocks
    data_blocks = []
    ec_blocks = []
    for b in range(num_blocks):
        block = data_codewords[b * block_size:(b + 1) * block_size]
        data_blocks.append(block)
        ec_blocks.append(_rs_encode(block, ec_per_block))

    stream = []
    for i in range(block_size):
        for b in range(num_blocks):
            stream.append(data_blocks[b][i])
    for i in range(ec_per_block):
        for b in range(num_blocks):
            stream.append(ec_blocks[b][i])

    bits = []
    for cw in stream:
        for shift in range(7, -1, -1):
            bits.append((cw >> shift) & 1)
    bits.extend([0] * remainder_bits)
    return bits


def _init_matrix(version: int):
    size, _, _, _, align_centers, _ = _VERSION_SPECS_M[version]
    matrix = [[None] * size for _ in range(size)]
    is_function = [[False] * size for _ in range(size)]

    def set_func(r: int, c: int, val: int):
        matrix[r][c] = val
        is_function[r][c] = True

    def place_finder(top: int, left: int):
        for dr in range(-1, 8):
            for dc in range(-1, 8):
                r, c = top + dr, left + dc
                if 0 <= r < size and 0 <= c < size:
                    if 0 <= dr <= 6 and 0 <= dc <= 6:
                        if dr in (0, 6) or dc in (0, 6) or (2 <= dr <= 4 and 2 <= dc <= 4):
                            set_func(r, c, 1)
                        else:
                            set_func(r, c, 0)
                    else:
                        set_func(r, c, 0)

    place_finder(0, 0)
    place_finder(0, size - 7)
    place_finder(size - 7, 0)

    # Alignment patterns
    for r_center in align_centers:
        for c_center in align_centers:
            if (r_center == 6 and c_center == 6) or (r_center == 6 and c_center == size - 7) or (r_center == size - 7 and c_center == 6):
                continue
            for dr in range(-2, 3):
                for dc in range(-2, 3):
                    val = 1 if (abs(dr) == 2 or abs(dc) == 2 or (dr == 0 and dc == 0)) else 0
                    set_func(r_center + dr, c_center + dc, val)

    # Timing patterns
    for i in range(8, size - 8):
        bit = 1 if i % 2 == 0 else 0
        if not is_function[6][i]:
            set_func(6, i, bit)
        if not is_function[i][6]:
            set_func(i, 6, bit)

    # Dark module + reserve format info cells
    set_func(size - 8, 8, 1)
    for i in range(9):
        if i != 6:
            if not is_function[8][i]:
                set_func(8, i, 0)
            if not is_function[i][8]:
                set_func(i, 8, 0)
    for i in range(size - 8, size):
        if not is_function[8][i]:
            set_func(8, i, 0)
    for i in range(size - 7, size):
        if not is_function[i][8]:
            set_func(i, 8, 0)

    return matrix, is_function


def _place_data_bits(matrix, is_function, bits: list[int]):
    size = len(matrix)
    bit_idx = 0
    upward = True
    col = size - 1
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if upward else range(size)
        for row in rows:
            for c_offset in (0, -1):
                c = col + c_offset
                if not is_function[row][c]:
                    matrix[row][c] = bits[bit_idx] if bit_idx < len(bits) else 0
                    bit_idx += 1
        col -= 2
        upward = not upward


def _mask_condition(mask_id: int, r: int, c: int) -> bool:
    if mask_id == 0:
        return (r + c) % 2 == 0
    if mask_id == 1:
        return r % 2 == 0
    if mask_id == 2:
        return c % 3 == 0
    if mask_id == 3:
        return (r + c) % 3 == 0
    if mask_id == 4:
        return (r // 2 + c // 3) % 2 == 0
    if mask_id == 5:
        return ((r * c) % 2 + (r * c) % 3) == 0
    if mask_id == 6:
        return ((r * c) % 2 + (r * c) % 3) % 2 == 0
    return ((r + c) % 2 + (r * c) % 3) % 2 == 0


def _write_format_bits(matrix, mask_id: int):
    # EC Level M = 00 -> 5-bit data = (0b00 << 3) | mask_id
    data = mask_id
    rem = data << 10
    poly = 0b10100110111
    for i in range(14, 9, -1):
        if rem & (1 << i):
            rem ^= poly << (i - 10)
    fmt = ((data << 10) | rem) ^ 0b101010000010010

    size = len(matrix)
    # Place around top-left finder
    coords_tl = [
        (8, 0), (8, 1), (8, 2), (8, 3), (8, 4), (8, 5), (8, 7), (8, 8),
        (7, 8), (5, 8), (4, 8), (3, 8), (2, 8), (1, 8), (0, 8),
    ]
    for bit_idx, (r, c) in enumerate(coords_tl):
        matrix[r][c] = (fmt >> (14 - bit_idx)) & 1

    # Place around bottom-left and top-right finders
    for bit_idx in range(7):
        matrix[size - 1 - bit_idx][8] = (fmt >> (14 - bit_idx)) & 1
    for bit_idx in range(7, 15):
        matrix[8][size - 15 + bit_idx] = (fmt >> (14 - bit_idx)) & 1


def _penalty_score(matrix) -> int:
    size = len(matrix)
    score = 0
    # Rule 1: 5+ consecutive same color in row/col
    for r in range(size):
        run_color = matrix[r][0]
        run_len = 1
        for c in range(1, size):
            if matrix[r][c] == run_color:
                run_len += 1
            else:
                if run_len >= 5:
                    score += 3 + (run_len - 5)
                run_color = matrix[r][c]
                run_len = 1
        if run_len >= 5:
            score += 3 + (run_len - 5)
    for c in range(size):
        run_color = matrix[0][c]
        run_len = 1
        for r in range(1, size):
            if matrix[r][c] == run_color:
                run_len += 1
            else:
                if run_len >= 5:
                    score += 3 + (run_len - 5)
                run_color = matrix[r][c]
                run_len = 1
        if run_len >= 5:
            score += 3 + (run_len - 5)

    # Rule 2: 2x2 blocks
    for r in range(size - 1):
        for c in range(size - 1):
            v = matrix[r][c]
            if v == matrix[r][c + 1] == matrix[r + 1][c] == matrix[r + 1][c + 1]:
                score += 3
    return score


def generate_qr_matrix(payload: str) -> list[list[int]]:
    payload_bytes = payload.encode('utf-8')
    version = _choose_version(len(payload_bytes))
    bits = _build_codeword_stream(payload_bytes, version)
    base_matrix, is_function = _init_matrix(version)
    _place_data_bits(base_matrix, is_function, bits)

    size = len(base_matrix)
    best_matrix = None
    best_score = float('inf')

    for mask_id in range(8):
        cand = [row[:] for row in base_matrix]
        for r in range(size):
            for c in range(size):
                if not is_function[r][c] and _mask_condition(mask_id, r, c):
                    cand[r][c] ^= 1
        _write_format_bits(cand, mask_id)
        sc = _penalty_score(cand)
        if sc < best_score:
            best_score = sc
            best_matrix = cand

    return best_matrix


def generate_qr_svg(payload: str, dark_color: str = "#181126", quiet_zone: int = 3) -> str:
    """
    Renders an inline SVG string for a scannable QR code.
    """
    matrix = generate_qr_matrix(payload)
    n = len(matrix)
    total = n + quiet_zone * 2
    rects = []
    for r, row in enumerate(matrix):
        for c, val in enumerate(row):
            if val == 1:
                rects.append(f'<rect x="{c + quiet_zone}" y="{r + quiet_zone}" width="1" height="1"/>')
    rects_str = "".join(rects)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total} {total}" '
        f'shape-rendering="crispEdges" role="img" aria-label="UPI Payment QR Code">'
        f'<rect width="{total}" height="{total}" fill="#FFFFFF"/>'
        f'<g fill="{dark_color}">{rects_str}</g>'
        f'</svg>'
    )
