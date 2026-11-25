"""Confidentialité des images stockées (M4) : effacement du bloc GPS EXIF, sans perte.

La position GPS éventuelle est lue sur les octets ENVOYÉS (``gps.read_exif_gps``) et n'est
enregistrée en base que si l'utilisateur le demande (``store_gps``). La copie conservée dans
STORAGE_DIR, elle, ne garde JAMAIS ce bloc : ses entrées sont vidées sur place.

Effacement « sur place » : le répertoire GPS (IFD 0x8825) de l'EXIF est vidé (nombre d'entrées
mis à 0, valeurs remplies de zéros). Aucun octet n'est déplacé, aucun pixel n'est réencodé :
l'image, son orientation EXIF et les autres balises restent identiques, donc le décodage et le
masque calculé par le modèle restent en correspondance exacte.

Conteneurs pris en charge : JPEG (APP1 « Exif »), PNG (bloc eXIf, CRC recalculé), WebP (bloc EXIF).
Limite : une position stockée ailleurs (XMP, autres formats) n'est pas effacée.
"""

import struct
import zlib

GPS_IFD = 0x8825
TYPE_SIZES = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8}


def _clear_gps_in_tiff(buf, start, length):
    """Vide le répertoire GPS d'un bloc TIFF situé dans ``buf`` ; retourne True si modifié."""
    end = start + length
    if length < 8 or end > len(buf):
        return False
    order = bytes(buf[start : start + 2])
    if order == b"II":
        fmt = "<"
    elif order == b"MM":
        fmt = ">"
    else:
        return False

    def u16(o):
        return struct.unpack_from(fmt + "H", buf, start + o)[0]

    def u32(o):
        return struct.unpack_from(fmt + "I", buf, start + o)[0]

    def inside(o, n):
        return o >= 0 and start + o + n <= end

    if not inside(2, 6) or u16(2) != 42:
        return False
    ifd0 = u32(4)
    if not inside(ifd0, 2):
        return False
    count0 = u16(ifd0)
    if not inside(ifd0 + 2, count0 * 12):
        return False
    gps_offset = None
    for i in range(count0):
        e = ifd0 + 2 + i * 12
        if u16(e) == GPS_IFD:
            gps_offset = u32(e + 8)
            break
    if gps_offset is None or not inside(gps_offset, 2):
        return False
    n = u16(gps_offset)
    if n == 0 or not inside(gps_offset + 2, n * 12):
        return False
    for i in range(n):
        e = gps_offset + 2 + i * 12
        typ, count = u16(e + 2), u32(e + 4)
        size = TYPE_SIZES.get(typ, 1) * count
        if size > 4:
            value = u32(e + 8)
            if inside(value, size):
                buf[start + value : start + value + size] = bytes(size)
        buf[start + e : start + e + 12] = bytes(12)
    struct.pack_into(fmt + "H", buf, start + gps_offset, 0)
    return True


def _jpeg(buf):
    changed, o = False, 2
    while o + 4 <= len(buf) and buf[o] == 0xFF:
        marker = buf[o + 1]
        if marker in (0xD9, 0xDA):
            break
        size = struct.unpack_from(">H", buf, o + 2)[0]
        if size < 2:
            break
        if marker == 0xE1 and bytes(buf[o + 4 : o + 10]) == b"Exif\x00\x00":
            changed |= _clear_gps_in_tiff(buf, o + 10, size - 8)
        o += 2 + size
    return changed


def _png(buf):
    changed, o = False, 8
    while o + 12 <= len(buf):
        length = struct.unpack_from(">I", buf, o)[0]
        ctype = bytes(buf[o + 4 : o + 8])
        if ctype == b"eXIf" and _clear_gps_in_tiff(buf, o + 8, length):
            crc = zlib.crc32(bytes(buf[o + 4 : o + 8 + length])) & 0xFFFFFFFF
            struct.pack_into(">I", buf, o + 8 + length, crc)
            changed = True
        if ctype == b"IEND":
            break
        o += 12 + length
    return changed


def _webp(buf):
    changed, o = False, 12
    while o + 8 <= len(buf):
        ctype = bytes(buf[o : o + 4])
        length = struct.unpack_from("<I", buf, o + 4)[0]
        if ctype == b"EXIF":
            skip = 6 if bytes(buf[o + 8 : o + 14]) == b"Exif\x00\x00" else 0
            changed |= _clear_gps_in_tiff(buf, o + 8 + skip, length - skip)
        o += 8 + length + (length % 2)
    return changed


def strip_gps(data):
    """Retourne ``(octets, modifié)`` : copie de ``data`` sans position GPS EXIF.

    ``data`` n'est jamais modifié. Si l'image ne contient pas de GPS EXIF (ou en cas de format
    non reconnu ou de structure invalide), les octets d'origine sont renvoyés tels quels.
    """
    buf = bytearray(data)
    try:
        if buf[:2] == b"\xff\xd8":
            changed = _jpeg(buf)
        elif buf[:8] == b"\x89PNG\r\n\x1a\n":
            changed = _png(buf)
        elif buf[:4] == b"RIFF" and buf[8:12] == b"WEBP":
            changed = _webp(buf)
        else:
            changed = False
    except (struct.error, IndexError):
        return data, False
    return (bytes(buf), True) if changed else (data, False)
