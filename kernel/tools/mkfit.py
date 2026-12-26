#!/usr/bin/env python3
"""Swap the kernel inside the DS's own boot image (a FIT) and fix its hash.

    mkfit.py <stock-boot.img> <new Image> <out.fit>

Takes everything else (device tree, resource image, signature template) from the stock image, so only
the kernel changes. Needs nothing but Python. Nothing is written to the DS."""
import hashlib, struct, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fitlib

def align(n, a=512):
    return (n + a - 1) // a * a

def find(root, *path):
    n = root
    for p in path:
        n = next(k for k in n[2] if k[0] == p)
    return n

def prop(node, name):
    return next(p for p in node[1] if p[0] == name)

def main(stock_path, image_path, out_path):
    stock = open(stock_path, 'rb').read()
    image = open(image_path, 'rb').read()
    h, root = fitlib.parse(stock)
    images = find(root, 'images')
    fdt, ker, res = (find(images, n) for n in ('fdt', 'kernel', 'resource'))
    get = lambda n, p: struct.unpack('>I', prop(n, p)[1])[0]
    pos = {n[0]: (get(n, 'data-position'), get(n, 'data-size')) for n in (fdt, ker, res)}
    blob = lambda name: stock[pos[name][0]:pos[name][0] + pos[name][1]]
    # check the stock image is what we think it is
    for n in (fdt, ker, res):
        want = prop(find(n, 'hash'), 'value')[1].hex()
        got = hashlib.sha256(blob(n[0])).hexdigest()
        assert want == got, f'stock {n[0]} hash does not match ({want} != {got})'
    # new layout: same order, 512-byte aligned, kernel replaced
    new_ker_pos = align(pos['kernel'][0])
    new_res_pos = new_ker_pos + align(len(image))
    end = new_res_pos + pos['resource'][1]
    total = align(end + 1024)
    fit = bytearray(stock[:pos['fdt'][0]])                  # header + FDT (patched below)
    base = h.off_struct

    def patch(node, name, val):
        p = prop(node, name)
        assert len(p[1]) == len(val), name
        fit[base + p[2]:base + p[2] + len(val)] = val
    patch(ker, 'data-size', struct.pack('>I', len(image)))
    patch(ker, 'data-position', struct.pack('>I', new_ker_pos))
    patch(find(ker, 'hash'), 'value', hashlib.sha256(image).digest())
    patch(res, 'data-position', struct.pack('>I', new_res_pos))
    patch(root, 'totalsize', struct.pack('>I', total))
    out = fit + blob('fdt')
    out += b'\0' * (new_ker_pos - len(out)) + image
    out += b'\0' * (new_res_pos - len(out)) + blob('resource')
    out += b'\0' * (total - len(out))
    open(out_path, 'wb').write(out)
    print(f'wrote {out_path}: {len(out):,} bytes (kernel {len(image):,} at {new_ker_pos:#x}, resource at {new_res_pos:#x})')

if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
