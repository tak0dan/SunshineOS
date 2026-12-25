"""RedSea CD images, the only CD format TempleOS V5.03 reads (it has no ISO9660 file system).

Layout follows RedSeaISO/RedSeaFmt in the TempleOS sources: ISO descriptors with publisher
"TempleOS RedSea" at blocks 16-18, the RedSea volume at sector 76, contiguous files, one
cluster per 512-byte sector, numbered from the start of the image."""
import pathlib
import struct

SECT, BLK = 512, 2048
VOL = 19 * BLK // SECT              # first sector of the volume (fixed by ISOInit without a boot record)
ENTRY = struct.Struct("<H38sqqQ")   # CDirEntry: attr, name, cluster, size, datetime
BOOT = struct.Struct("<3xB4x5q")    # CRedSeaBoot: signature, drv_offset, sects, root_clus, bitmap_sects, id
DIR, FILE = 0x810, 0x800            # contiguous, plus directory
DATE = 739984 << 32                 # fixed CDate (2026), so the same input gives the same image
SPARE = 256                         # free sectors at the end: the drive reads ahead


def _sects(size):
    return (size + SECT - 1) // SECT


def _dir_size(path):
    return _sects((sum(1 for _ in path.iterdir()) + 3) * ENTRY.size) * SECT   # . .. and the end mark


def build(src_dir, out_path):
    src = pathlib.Path(src_dir)
    nodes = [src, *sorted(src.rglob("*"))]
    sizes = {p: _dir_size(p) if p.is_dir() else p.stat().st_size for p in nodes}
    used = 1 + sum(_sects(s) for s in sizes.values())
    bitmap_sects = 1
    while True:     # round the image up to whole CD blocks, then size the bitmap for it
        sects = (VOL + bitmap_sects + used + SPARE + 3) // 4 * 4 - VOL
        need = (sects + SECT * 8 - 1) // (SECT * 8)
        if need == bitmap_sects:
            break
        bitmap_sects = need
    data = VOL + bitmap_sects       # this sector stays unused, as RedSeaFmt leaves it
    clus, at = {}, data + 1
    for p in nodes:
        clus[p] = at
        at += _sects(sizes[p])

    image = bytearray((VOL + sects) * SECT)

    def put(sector, blob):
        image[sector * SECT:sector * SECT + len(blob)] = blob

    for block, kind in ((16, 1), (17, 2), (18, 255)):
        desc = bytearray(BLK)
        desc[:7] = struct.pack("<B5sB", kind, b"CD001", 1)
        if kind != 255:
            struct.pack_into("<I", desc, 80, len(image) // BLK)
            struct.pack_into(">I", desc, 84, len(image) // BLK)
            desc[314:329] = b"TempleOS RedSea"    # CISOPriDesc.publisher_id, 4 bytes before ISO9660's
        put(block * BLK // SECT, desc)
    boot = bytearray(SECT)
    BOOT.pack_into(boot, 0, 0x88, VOL, sects, clus[src], bitmap_sects, 1)
    boot[510:] = b"\x55\xaa"
    put(VOL, boot)
    bits = (1 << (at - data)) - 1
    put(VOL + 1, bits.to_bytes((at - data + 7) // 8, "little"))

    def entry(name, p, size=None):
        if len(name.encode()) > 37:     # the 38-byte field keeps a NUL, or TempleOS reads on into the next field
            raise ValueError(f"{name}: over 37 bytes")
        attr = DIR if p.is_dir() else FILE
        return ENTRY.pack(attr, name.encode(), clus[p], sizes[p] if size is None else size, DATE)

    for p in nodes:
        if not p.is_dir():
            put(clus[p], p.read_bytes())
            continue
        parent = src if p == src else p.parent
        entries = [entry("." if p == src else p.name, p), entry("..", parent, 0)]
        entries += [entry(c.name, c) for c in sorted(p.iterdir())]
        put(clus[p], b"".join(entries))
    pathlib.Path(out_path).write_bytes(image)


def read(path):
    """Return {path: bytes} for every file of a RedSea CD image."""
    image = pathlib.Path(path).read_bytes()
    for sector in (VOL, VOL + 3 * BLK // SECT):    # the second is where a bootable CD has it
        signature, _, _, root, _, _ = BOOT.unpack_from(image, sector * SECT)
        if signature == 0x88:
            break
    else:
        raise ValueError(f"{path}: not a RedSea CD")
    out = {}

    seen = set()

    def walk(cluster, prefix):
        if cluster in seen or not 0 < cluster * SECT < len(image):
            raise ValueError(f"{path}: directory loop or cluster outside the image")
        seen.add(cluster)
        at = cluster * SECT + 2 * ENTRY.size    # past . and ..
        while at + ENTRY.size <= len(image) and image[at + 2]:
            attr, name, child, size, _ = ENTRY.unpack_from(image, at)
            name = prefix + name.split(b"\0")[0].decode("latin-1")
            if attr & 0x100:        # deleted
                pass
            elif attr & 0x10:
                walk(child, name + "/")
            else:
                out[name] = image[child * SECT:child * SECT + size]
            at += ENTRY.size

    walk(root, "")
    return out
