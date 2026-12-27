"""Generate the DAM Windows icon and web logo using standard Python."""
import math
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def segment_distance(x, y, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(x - ax - t * dx, y - ay - t * dy)


def pixel(x, y):
    # Rounded square with a subtle diagonal gradient.
    qx, qy = abs(x - .5) - .30, abs(y - .5) - .30
    edge = math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - .17
    if edge > 0:
        return (0, 0, 0, 0)
    light = max(0, 1 - math.hypot(x - .18, y - .05))
    base = (24 + 18 * light, 26 + 20 * light, 28 + 20 * light)
    if edge > -.014:
        base = (86, 91, 91)
    segments = ((.30, .28, .30, .72), (.30, .28, .55, .28),
                (.55, .28, .70, .40), (.70, .40, .70, .60),
                (.70, .60, .55, .72), (.55, .72, .30, .72))
    d = min(segment_distance(x, y, *s) for s in segments)
    if d < .033:
        return (236, 241, 238, 255)
    glow = max(0, 1 - d / .11) * .20
    return tuple(int(v + (c - v) * glow) for v, c in zip(base, (174, 199, 188))) + (255,)


def png(size):
    rows = bytearray()
    for y in range(size):
        rows.append(0)
        for x in range(size):
            samples = [pixel((x + dx) / size, (y + dy) / size)
                       for dx, dy in ((.25, .25), (.75, .25), (.25, .75), (.75, .75))]
            alpha = sum(p[3] for p in samples)
            rgb = [round(sum(p[c] * p[3] for p in samples) / alpha) if alpha else 0 for c in range(3)]
            rows.extend((*rgb, round(alpha / 4)))

    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff)

    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(rows, 9)) + chunk(b'IEND', b''))


if __name__ == '__main__':
    sizes = (16, 32, 48, 64, 128, 256)
    images = [png(size) for size in sizes]
    offset = 6 + 16 * len(sizes)
    entries = bytearray()
    for size, data in zip(sizes, images):
        entries.extend(struct.pack('<BBBBHHII', size % 256, size % 256, 0, 0, 1, 32, len(data), offset))
        offset += len(data)
    (ROOT / 'dam.ico').write_bytes(struct.pack('<HHH', 0, 1, len(sizes)) + entries + b''.join(images))
    (ROOT / 'static' / 'logo.png').write_bytes(images[-1])
