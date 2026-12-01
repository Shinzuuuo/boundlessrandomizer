"""Minimal NDS ROM access that patches files *in place*.

The ROM is never rebuilt: every edit keeps the original file size (or shrinks
it inside its original slot), so the hack's layout, the DSi header and all
other data stay untouched.
"""
import hashlib
import struct

import ndspy.codeCompression as blz


class RomError(Exception):
    pass


class Rom:
    def __init__(self, path):
        with open(path, 'rb') as f:
            self.data = bytearray(f.read())
        if len(self.data) < 0x200:
            raise RomError("Datei ist zu klein für eine NDS-ROM.")
        self.fat_off = struct.unpack_from('<I', self.data, 0x48)[0]
        self._paths = self._read_fnt()

    # ---- header ---------------------------------------------------------
    @property
    def title(self):
        return bytes(self.data[0:12]).rstrip(b'\0').decode('ascii', 'replace')

    @property
    def game_code(self):
        return bytes(self.data[0x0C:0x10]).decode('ascii', 'replace')

    def md5(self):
        return hashlib.md5(self.data).hexdigest()

    # ---- file system ----------------------------------------------------
    def _read_fnt(self):
        d = self.data
        fnt = struct.unpack_from('<I', d, 0x40)[0]
        paths = {}

        def walk(dir_id, prefix):
            sub_off, first_id = struct.unpack_from('<IH', d, fnt + (dir_id & 0xFFF) * 8)
            p, fid = fnt + sub_off, first_id
            while True:
                ln = d[p]
                p += 1
                if ln == 0:
                    break
                name = bytes(d[p:p + (ln & 0x7F)]).decode('latin-1')
                p += ln & 0x7F
                if ln & 0x80:
                    sub_id = struct.unpack_from('<H', d, p)[0]
                    p += 2
                    walk(sub_id, prefix + name + '/')
                else:
                    paths[prefix + name] = fid
                    fid += 1

        walk(0xF000, '')
        return paths

    def file_id(self, path):
        try:
            return self._paths[path]
        except KeyError:
            raise RomError(f"Datei {path} nicht in der ROM gefunden.") from None

    def file_range(self, fid):
        return struct.unpack_from('<II', self.data, self.fat_off + fid * 8)

    def narc(self, path):
        s, e = self.file_range(self.file_id(path))
        return Narc(self, s, e, path)

    def file_count(self):
        return struct.unpack_from('<I', self.data, 0x4C)[0] // 8

    def replace_file(self, path, blob):
        """Replace a file, growing it only into the unused gap before the next file."""
        fid = self.file_id(path)
        s, e = self.file_range(fid)
        limit = min((self.file_range(i)[0] for i in range(self.file_count())
                     if self.file_range(i)[0] > s), default=s)
        if s + len(blob) > limit:
            raise RomError(f"{path} passt nicht mehr an seinen Platz in der ROM.")
        for i in range(self.file_count()):     # no other file may overlap the new range
            os_, oe = self.file_range(i)
            if i != fid and os_ < s + len(blob) and oe > s and oe > os_:
                raise RomError(f"{path} würde eine andere Datei überschreiben.")
        self.data[s:s + len(blob)] = blob
        if s + len(blob) < e:
            self.data[s + len(blob):e] = b'\xff' * (e - s - len(blob))
        struct.pack_into('<I', self.data, self.fat_off + fid * 8 + 4, s + len(blob))

    def save(self, path):
        with open(path, 'wb') as f:
            f.write(self.data)

    # ---- arm9 ---------------------------------------------------------------
    def read_arm9(self):
        """Return (decompressed arm9 code, RAM address it is loaded to)."""
        off, _entry, ram, size = struct.unpack_from('<IIII', self.data, 0x20)
        raw = bytes(self.data[off:off + size])
        footer = struct.unpack_from('<I', raw, len(raw) - 8)[0]
        if footer >> 24 in (8, 12, 16) and footer & 0xFFFFFF <= len(raw):
            return blz_decompress(raw), ram
        return raw, ram

    # ---- overlays ---------------------------------------------------------
    def overlay_entry(self, overlay_id):
        tbl_off, tbl_size = struct.unpack_from('<II', self.data, 0x50)
        for k in range(tbl_size // 32):
            e = tbl_off + k * 32
            if struct.unpack_from('<I', self.data, e)[0] == overlay_id:
                return e
        raise RomError(f"Overlay {overlay_id} nicht gefunden.")

    def read_overlay(self, overlay_id):
        e = self.overlay_entry(overlay_id)
        fid, cflags = struct.unpack_from('<II', self.data, e + 24)
        s, end = self.file_range(fid)
        raw = bytes(self.data[s:end])
        return blz.decompress(raw) if cflags >> 24 & 1 else raw

    def write_overlay(self, overlay_id, code):
        """Write overlay code back (recompressing if needed) inside its original slot."""
        e = self.overlay_entry(overlay_id)
        fid, cflags = struct.unpack_from('<II', self.data, e + 24)
        s, end = self.file_range(fid)
        compressed = bool(cflags >> 24 & 1)
        blob = blz.compress(bytes(code)) if compressed else bytes(code)
        if len(blob) > end - s:
            raise RomError(f"Overlay {overlay_id} passt nach dem Komprimieren nicht mehr.")
        self.data[s:s + len(blob)] = blob
        self.data[s + len(blob):end] = b'\xff' * (end - s - len(blob))
        struct.pack_into('<I', self.data, self.fat_off + fid * 8 + 4, s + len(blob))
        if compressed:
            struct.pack_into('<I', self.data, e + 28, (cflags & 0xFF000000) | len(blob))


class Narc:
    """A NARC archive living inside the ROM; members can be overwritten in place."""

    def __init__(self, rom, start, end, path=''):
        d = rom.data
        if d[start:start + 4] != b'NARC':
            raise RomError(f"{path} ist kein NARC-Archiv.")
        self.rom = rom
        p = start + struct.unpack_from('<H', d, start + 12)[0]
        if d[p:p + 4] != b'BTAF':
            raise RomError(f"{path}: BTAF fehlt.")
        btaf_size, count = struct.unpack_from('<IH', d, p + 4)
        self.entries = [struct.unpack_from('<II', d, p + 12 + i * 8) for i in range(count)]
        p += btaf_size
        if d[p:p + 4] != b'BTNF':
            raise RomError(f"{path}: BTNF fehlt.")
        p += struct.unpack_from('<I', d, p + 4)[0]
        if d[p:p + 4] != b'GMIF':
            raise RomError(f"{path}: GMIF fehlt.")
        self.base = p + 8

    def __len__(self):
        return len(self.entries)

    def get(self, i):
        s, e = self.entries[i]
        return bytes(self.rom.data[self.base + s:self.base + e])

    def all(self):
        return [self.get(i) for i in range(len(self))]

    def put(self, i, blob):
        s, e = self.entries[i]
        if len(blob) != e - s:
            raise RomError("Interner Fehler: Dateigröße darf sich nicht ändern.")
        self.rom.data[self.base + s:self.base + e] = blob


def narc_parts(blob):
    """Split a NARC file into (members, btnf_section)."""
    p = struct.unpack_from('<H', blob, 12)[0]
    btaf_size, count = struct.unpack_from('<IH', blob, p + 4)
    entries = [struct.unpack_from('<II', blob, p + 12 + i * 8) for i in range(count)]
    q = p + btaf_size
    btnf = blob[q:q + struct.unpack_from('<I', blob, q + 4)[0]]
    g = q + len(btnf) + 8
    return [blob[g + s:g + e] for s, e in entries], btnf


def build_narc(members, btnf, pad=b'\xff'):
    """Build a NARC file (members 4-byte aligned, like the game's own archives)."""
    entries, data = [], bytearray()
    for m in members:
        if len(data) % 4:
            data += pad * (4 - len(data) % 4)
        entries.append((len(data), len(data) + len(m)))
        data += m
    btaf = b'BTAF' + struct.pack('<IHH', 12 + 8 * len(members), len(members), 0) + \
        b''.join(struct.pack('<II', s, e) for s, e in entries)
    gmif = b'GMIF' + struct.pack('<I', 8 + len(data)) + bytes(data)
    body = btaf + btnf + gmif
    return b'NARC' + struct.pack('<HHIHH', 0xFFFE, 0x0100, 16 + len(body), 16, 3) + body


def blz_decompress(data):
    """Backwards-LZ (DS code) decompression; tolerant of the hack's non-standard padding."""
    data = bytearray(data)
    hdr, extra = struct.unpack_from('<II', data, len(data) - 8)
    clen, hlen = hdr & 0xFFFFFF, hdr >> 24
    start = len(data) - clen
    src = data[start:len(data) - hlen]
    out = bytearray(len(data) + extra)
    out[:start] = data[:start]
    o, i = len(out), len(src)
    while o > start and i > 0:
        i -= 1
        flags = src[i]
        for _ in range(8):
            if o <= start or i <= 0:
                break
            if flags & 0x80:
                i -= 2
                v = src[i + 1] << 8 | src[i]
                n, disp = (v >> 12) + 3, (v & 0xFFF) + 3
                for _ in range(n):
                    o -= 1
                    out[o] = out[o + disp]
                    if o <= start:
                        break
            else:
                i -= 1
                o -= 1
                out[o] = src[i]
            flags = (flags << 1) & 0xFF
    return bytes(out)
