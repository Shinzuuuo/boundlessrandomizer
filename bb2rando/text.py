"""Gen-5 (Black/White, Black 2/White 2) message file decoding."""
import struct


def _rotate_right3(key):
    return ((key >> 3) | (key << 13)) & 0xFFFF


def _chars_to_str(dec):
    s = []
    for ch in dec:
        if ch == 0xFFFF:
            break
        if ch == 0xFFFE:
            s.append('\n')
        elif ch == 0xF000:
            s.append('{cmd}')
        elif 0xD800 <= ch <= 0xDFFF:
            s.append('?')
        else:
            s.append(chr(ch))
    return ''.join(s)


def decode_text(buf):
    """Decode a message file (first block) into a list of strings.

    Each line is XOR-encrypted; the key is derived from the last (terminator)
    character and rotated right by 3 bits while walking backwards.
    """
    _nblocks, nentries = struct.unpack_from('<HH', buf, 0)
    boff = struct.unpack_from('<I', buf, 12)[0]
    out = []
    for i in range(nentries):
        off, ln, _ = struct.unpack_from('<IHH', buf, boff + 4 + i * 8)
        enc = struct.unpack_from('<%dH' % ln, buf, boff + off)
        if not enc:
            out.append('')
            continue
        key = enc[-1] ^ 0xFFFF
        dec = [0] * ln
        for j in range(ln - 1, -1, -1):
            dec[j] = enc[j] ^ key
            key = _rotate_right3(key)
        out.append(_chars_to_str(dec))
    return out


def encode_text(lines, key=0x1234):
    """Build a message file from plain strings (inverse of decode_text; used by tests)."""
    table, body = b'', b''
    data_start = 4 + len(lines) * 8
    for s in lines:
        chars = [ord(c) for c in s] + [0xFFFF]
        enc = [0] * len(chars)
        k = key
        for j in range(len(chars) - 1, -1, -1):
            enc[j] = chars[j] ^ k
            k = _rotate_right3(k)
        table += struct.pack('<IHH', data_start + len(body), len(enc), 0)
        body += struct.pack('<%dH' % len(enc), *enc)
    block = struct.pack('<I', 4 + len(table) + len(body)) + table + body
    header = struct.pack('<HHIII', 1, len(lines), len(block), 0, 16)
    return header + block
