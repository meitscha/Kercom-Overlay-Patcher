"""Liest und ersetzt die eingebetteten Frontend-Dateien einer Tauri-2-EXE (KerCom).

Tauri legt das Frontend als phf-Map (&str -> &[u8], brotli-komprimiert) in .rdata ab.
Jeder Eintrag ist 32 Byte: key_ptr, key_len, value_ptr, value_len (absolute VAs).
Beim Ersetzen kommen die neuen Daten in eine zusätzliche PE-Sektion ".kcmod"; nur die
value-Zeiger der Tabelle werden umgebogen (die vorhandenen Relocation-Einträge passen weiter).
"""
import re
import struct

import brotli
import pefile

ANCHOR = b"/index.html"
MOD_SECTION = b".kcmod"


class AssetError(Exception):
    pass


def _align(x, a):
    return (x + a - 1) // a * a


class KercomExe:
    def __init__(self, data: bytes):
        self.data = bytes(data)
        try:
            self.pe = pefile.PE(data=self.data, fast_load=True)
        except pefile.PEFormatError as e:
            raise AssetError(f"Keine gültige Programmdatei: {e}") from e
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self._rows = None

    @classmethod
    def load(cls, path):
        with open(path, "rb") as f:
            return cls(f.read())

    # ---------- Infos ----------
    @property
    def is_patched(self) -> bool:
        return any(s.Name.rstrip(b"\0") == MOD_SECTION for s in self.pe.sections)

    def version(self) -> str:
        pe = pefile.PE(data=self.data, fast_load=True)
        pe.parse_data_directories([pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"]])
        try:
            for fi in pe.FileInfo or []:
                for entry in fi:
                    for st in getattr(entry, "StringTable", []):
                        v = st.entries.get(b"ProductVersion") or st.entries.get(b"FileVersion")
                        if v:
                            return v.decode(errors="replace")
        except Exception:
            pass
        return "unbekannt"

    # ---------- Tabelle ----------
    def _va2off(self, va):
        try:
            return self.pe.get_offset_from_rva(va - self.base)
        except Exception:
            return None

    def _entry(self, off):
        if off < 0 or off + 32 > len(self.data):
            return None
        kp, kl, vp, vl = struct.unpack_from("<QQQQ", self.data, off)
        ko, vo = self._va2off(kp), self._va2off(vp)
        if ko is None or vo is None or not (0 < kl < 512) or not (0 < vl < 200_000_000):
            return None
        key = self.data[ko:ko + kl]
        if not key.startswith(b"/"):
            return None
        try:
            return key.decode(), vo, vl
        except UnicodeDecodeError:
            return None

    def rows(self):
        """[(tabellen_offset, key, value_off, value_len)]"""
        if self._rows is not None:
            return self._rows
        for m in re.finditer(re.escape(ANCHOR), self.data):
            try:
                va = self.base + self.pe.get_rva_from_offset(m.start())
            except Exception:
                continue
            needle = struct.pack("<QQ", va, len(ANCHOR))
            for n in re.finditer(re.escape(needle), self.data):
                o = n.start()
                if not self._entry(o):
                    continue
                while self._entry(o - 32):
                    o -= 32
                rows = []
                while (e := self._entry(o)):
                    rows.append((o, *e))
                    o += 32
                if len(rows) > 1:
                    self._rows = rows
                    return rows
        raise AssetError("In dieser Datei wurden keine KerCom-Oberflächendateien gefunden.")

    def keys(self):
        return [r[1] for r in self.rows()]

    def get(self, key) -> bytes:
        for _, k, vo, vl in self.rows():
            if k == key:
                raw = self.data[vo:vo + vl]
                try:
                    return brotli.decompress(raw)
                except brotli.error:
                    return raw
        raise KeyError(key)

    def find(self, pattern) -> str:
        """Genau einen Schlüssel per Regex finden."""
        hits = [k for k in self.keys() if re.fullmatch(pattern, k)]
        if len(hits) != 1:
            raise AssetError(f"Datei {pattern!r} nicht eindeutig gefunden ({len(hits)} Treffer).")
        return hits[0]

    # ---------- Patchen ----------
    def patched(self, replacements: dict) -> bytes:
        """Neue EXE-Bytes, in denen die genannten Dateien ersetzt sind. Prüft sich selbst."""
        if self.is_patched:
            raise AssetError("Diese EXE ist schon verändert – als Basis wird eine Original-EXE gebraucht.")
        rows = {k: off for off, k, _, _ in self.rows()}
        for k in replacements:
            if k not in rows:
                raise AssetError(f"Datei {k} gibt es in dieser KerCom-Version nicht.")

        pe = self.pe
        oh = pe.OPTIONAL_HEADER
        fa, sa = oh.FileAlignment, oh.SectionAlignment
        last = pe.sections[-1]
        hdr_off = last.get_file_offset() + 40
        if hdr_off + 40 > oh.SizeOfHeaders:
            raise AssetError("Kein Platz für eine weitere Sektion in der EXE.")
        if last.PointerToRawData + last.SizeOfRawData != len(self.data):
            raise AssetError("Unerwarteter Aufbau der EXE (Daten hinter der letzten Sektion).")

        new_rva = _align(last.VirtualAddress + max(last.Misc_VirtualSize, last.SizeOfRawData), sa)
        new_raw = _align(len(self.data), fa)
        data = bytearray(self.data) + b"\0" * (new_raw - len(self.data))
        blob = bytearray()
        for key, content in replacements.items():
            comp = brotli.compress(content, quality=11)
            pos = len(blob)
            blob += comp + b"\0" * (_align(len(comp), 16) - len(comp))
            struct.pack_into("<QQ", data, rows[key] + 16, self.base + new_rva + pos, len(comp))
        vsize = len(blob)
        blob += b"\0" * (_align(len(blob), fa) - len(blob))
        data += blob

        struct.pack_into("<8sIIIIIIHHI", data, hdr_off, MOD_SECTION.ljust(8, b"\0"), vsize, new_rva,
                         len(blob), new_raw, 0, 0, 0, 0, 0x40000040)  # INITIALIZED_DATA | MEM_READ
        struct.pack_into("<H", data, pe.FILE_HEADER.get_file_offset() + 2, pe.FILE_HEADER.NumberOfSections + 1)
        ohoff = oh.get_file_offset()
        # Offsets im PE32+-Optional-Header: 8 SizeOfInitializedData, 56 SizeOfImage, 64 CheckSum
        struct.pack_into("<I", data, ohoff + 8, oh.SizeOfInitializedData + len(blob))
        struct.pack_into("<I", data, ohoff + 56, _align(new_rva + vsize, sa))
        struct.pack_into("<I", data, ohoff + 64, 0)
        out = bytes(data)
        self._verify(out, replacements)
        return out

    def _verify(self, out: bytes, replacements: dict):
        new = KercomExe(out)
        a, b = self.pe.OPTIONAL_HEADER, new.pe.OPTIONAL_HEADER
        for f in ("AddressOfEntryPoint", "ImageBase", "SizeOfCode", "SizeOfHeaders", "Subsystem",
                  "DllCharacteristics", "SectionAlignment", "FileAlignment"):
            if getattr(a, f) != getattr(b, f):
                raise AssetError(f"Selbstkontrolle fehlgeschlagen ({f}). Es wurde nichts verändert.")
        if not new.is_patched or len(new.pe.sections) != len(self.pe.sections) + 1:
            raise AssetError("Selbstkontrolle fehlgeschlagen (Sektionen). Es wurde nichts verändert.")
        if new.keys() != self.keys():
            raise AssetError("Selbstkontrolle fehlgeschlagen (Dateiliste). Es wurde nichts verändert.")
        for k in self.keys():
            want = replacements.get(k)
            if want is not None:
                if new.get(k) != want:
                    raise AssetError(f"Selbstkontrolle fehlgeschlagen ({k}). Es wurde nichts verändert.")
        # unveränderte Dateien zeigen weiter auf dieselben Bytes
        for (o1, k1, v1, l1), (o2, k2, v2, l2) in zip(self.rows(), new.rows()):
            if k1 not in replacements and (v1, l1) != (v2, l2):
                raise AssetError(f"Selbstkontrolle fehlgeschlagen ({k1}). Es wurde nichts verändert.")
        # Außer Header und den umgebogenen Tabellenzeigern ist der alte Teil Byte für Byte gleich
        allowed = [(0, self.pe.OPTIONAL_HEADER.SizeOfHeaders)]
        allowed += [(o + 16, o + 32) for o, k, _, _ in self.rows() if k in replacements]
        allowed.sort()
        pos = 0
        for s, e in allowed:
            if out[pos:s] != self.data[pos:s]:
                raise AssetError("Selbstkontrolle fehlgeschlagen (Programmcode verändert). Es wurde nichts verändert.")
            pos = e
        if out[pos:len(self.data)] != self.data[pos:]:
            raise AssetError("Selbstkontrolle fehlgeschlagen (Programmcode verändert). Es wurde nichts verändert.")
