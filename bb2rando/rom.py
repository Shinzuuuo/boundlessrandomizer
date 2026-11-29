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

    def save(self, path):
        with open(path, 'wb') as f:
            f.write(self.data)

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
