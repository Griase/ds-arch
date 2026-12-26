"""Tiny FDT/FIT reader+writer helpers (our own)."""
import struct
FDT_BEGIN, FDT_END_NODE, FDT_PROP, FDT_NOP, FDT_END = 1, 2, 3, 4, 9
class Hdr:
    def __init__(s, d):
        (s.magic, s.total, s.off_struct, s.off_str, s.off_rsv, s.ver, s.lastcomp, s.bootcpu, s.size_str, s.size_struct) = struct.unpack('>10I', d[:40])
def parse(d):
    h = Hdr(d); assert h.magic == 0xd00dfeed, hex(h.magic)
    st = d[h.off_struct:h.off_struct + h.size_struct]; sb = d[h.off_str:h.off_str + h.size_str]
    pos = 0
    def cstr(b, o):
        e = b.index(b'\0', o); return b[o:e].decode('latin1')
    def node(pos):
        assert struct.unpack('>I', st[pos:pos+4])[0] == FDT_BEGIN; pos += 4
        name = cstr(st, pos); pos += (len(name) + 1 + 3) & ~3
        props = []; kids = []
        while True:
            t = struct.unpack('>I', st[pos:pos+4])[0]
            if t == FDT_PROP:
                ln, no = struct.unpack('>II', st[pos+4:pos+12]); pos += 12
                props.append((cstr(sb, no), st[pos:pos+ln], pos)); pos += (ln + 3) & ~3
            elif t == FDT_BEGIN:
                k, pos = node(pos); kids.append(k)
            elif t == FDT_END_NODE: pos += 4; break
            elif t == FDT_NOP: pos += 4
            else: raise ValueError('bad tag %x at %x' % (t, pos))
        return (name, props, kids), pos
    root, _ = node(0)
    return h, root
def dump(n, ind=0, maxlen=48):
    name, props, kids = n
    print('  ' * ind + (name or '/') + ' {')
    for p, v, _ in props:
        if len(v) <= maxlen:
            s = v.decode('latin1') if v and all(32 <= c < 127 or c == 0 for c in v) else (v.hex() if len(v) != 4 else str(struct.unpack('>I', v)[0]))
            print('  ' * (ind + 1) + f'{p} = {s.replace(chr(0), "|")}')
        else: print('  ' * (ind + 1) + f'{p} = <{len(v)} bytes>')
    for k in kids: dump(k, ind + 1, maxlen)
    print('  ' * ind + '}')
