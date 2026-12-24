"""A linker for exactly one small object file -> a 64-bit Windows program, for computers without Windows tools"""
import struct, sys
o = open(sys.argv[1], 'rb').read(); U = struct.unpack_from
_, ns, _, sp, nsym, ohs, _ = U('<HHIIIHH', o, 0); stro = sp + nsym * 18
name = lambda b: o[stro + U('<I', b, 4)[0]:].split(b'\0')[0].decode() if b[:4] == b'\0\0\0\0' else b.rstrip(b'\0').decode()
syms, i = {}, 0
while i < nsym:
    e = o[sp + 18 * i:sp + 18 * i + 18]; v, sec, typ, cl, aux = U('<IhHBB', e, 8); syms[i] = (name(e[:8]), v, sec, cl); i += 1 + aux
secs = []
for i in range(ns):
    h = 20 + ohs + 40 * i; nm = o[h:h + 8].rstrip(b'\0').decode(); vs, va, size, raw, rel, _, nr, _, ch = U('<IIIIIIHHI', o, h + 8)
    secs.append(dict(name=nm, data=bytearray(o[raw:raw + size]) if raw else bytearray(size), rel=[U('<IIH', o, rel + 10 * k) for k in range(nr)], ch=ch, keep=not ch & 0x800 and size > 0 and not nm.startswith(('.pdata', '.xdata', '.llvm', '.debug'))))
K = 'GetCommandLineA GetStdHandle WriteFile ExitProcess Sleep GetTickCount'.split(); BASE = 0x140000000
text, data = bytearray(), bytearray()
for s in secs:
    if s['keep']:
        d = text if s['ch'] & 0x20 else data; d.extend(b'\0' * (-len(d) % 16)); s['in'], s['off'] = d, len(d); d.extend(s['data'])
need = sorted({n[6:] for n, v, sec, c in syms.values() if n.startswith('__imp_')}); T = 0x1000; D = T + (len(text) + 0xfff & ~0xfff)
data.extend(b'\0' * (-len(data) % 16)); dlls = [d for d in (('KERNEL32.dll', [n for n in need if n in K]), ('win32u.dll', [n for n in need if n.startswith('Nt')]), ('USER32.dll', [n for n in need if n not in K and not n.startswith('Nt')])) if d[1]]
idt = len(data); data.extend(b'\0' * 20 * (len(dlls) + 1)); iat = {}
def add(b): p = len(data); data.extend(b + b'\0' * (-len(b) % 8)); return p
for k, (dll, fs) in enumerate(dlls):
    hints = [D + add(b'\0\0' + f.encode() + b'\0') for f in fs]; nm = D + add(dll.encode() + b'\0'); tab = b''.join(struct.pack('<Q', h) for h in hints + [0])
    ilt, ia = D + add(tab), D + add(tab); struct.pack_into('<IIIII', data, idt + 20 * k, ilt, 0, 0, nm, ia); iat.update({'__imp_' + f: ia + 8 * j for j, f in enumerate(fs)})
def where(sym):
    n, v, sec, _ = syms[sym]
    if n in iat: return iat[n]
    s = secs[sec - 1]; assert sec > 0 and s['keep'], n; return (T if s['in'] is text else D) + s['off'] + v
for s in secs:
    if s['keep']:
        for va, sy, ty in s['rel']:
            assert ty in (4, 5, 6, 7, 8, 9), ('relocation', ty); at = s['off'] + va; add_ = U('<i', s['in'], at)[0]; here = (T if s['in'] is text else D) + at + 4 + (ty - 4)
            struct.pack_into('<i', s['in'], at, where(sy) + add_ - here)
entry = where(next(i for i, s in syms.items() if s[0] == 'start')); al = lambda n, a: n + a - 1 & ~(a - 1)
rt, rd = al(len(text), 512), al(len(data), 512); size = D + al(len(data), 4096)
hd = b'MZ' + b'\0' * 58 + struct.pack('<I', 64) + b'PE\0\0' + struct.pack('<HHIIIHH', 0x8664, 2, 0, 0, 0, 240, 0x23)
hd += struct.pack('<HBBIIIIIQIIHHHHHHIIIIHHQQQQII', 0x20b, 14, 0, rt, rd, 0, entry, T, BASE, 4096, 512, 6, 0, 0, 0, 6, 0, 0, size, 512, 0, 3, 0x100, 1 << 20, 4096, 1 << 20, 4096, 0, 16)
hd += struct.pack('<II', 0, 0) + struct.pack('<II', D + idt, 20 * (len(dlls) + 1)) + b'\0' * 8 * 14
hd += struct.pack('<8sIIIIIIHHI', b'.text', len(text), T, rt, 512, 0, 0, 0, 0, 0x60000020) + struct.pack('<8sIIIIIIHHI', b'.data', len(data), D, rd, 512 + rt, 0, 0, 0, 0, 0xC0000040)
open(sys.argv[2], 'wb').write(hd.ljust(512, b'\0') + bytes(text).ljust(rt, b'\0') + bytes(data).ljust(rd, b'\0')); print(sys.argv[2], len(need), 'functions')
