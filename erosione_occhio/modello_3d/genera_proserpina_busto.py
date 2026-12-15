#!/usr/bin/env python3
"""Busto classico "Proserpina" — fallback procedurale di EROSIONE // OCCHIO.

Il modello effettivamente servito dall'app è la scansione reale dell'opera,
preparata da prepara_ratto.py. Questo generatore resta come riserva nel caso
l'STL della scansione non sia disponibile: produce un busto femminile con
testa ruotata e reclinata, capelli mossi raccolti, panneggio a pieghe e
piedistallo, nello stesso tema e nella stessa postura. Non è una copia
filologica dell'opera.

Tecnica: campo di distanza con segno (SDF) costruito con primitive
(sfere, ellissoidi, capsule, scatole arrotondate) unite con min smooth,
poi superficie estratta con marching cubes.

Uso:
    python genera_proserpina_busto.py                  # STL web + STL stampa + anteprima
    python genera_proserpina_busto.py --no-print       # solo versione leggera
    python genera_proserpina_busto.py --print-spacing 0.5 --no-preview

Output:
    ratto_di_proserpina.stl         versione leggera per la scena WebGL (~38k triangoli)
    ratto_di_proserpina_stampa.stl  versione fine per la stampa 3D (~190k triangoli)
    anteprima_proserpina.png        tre viste di controllo

Entrambe in millimetri, base a z = 0, un unico solido chiuso (watertight).
"""

import argparse
import os
import time

import numpy as np
from skimage import measure

OUT_DIR = os.path.dirname(os.path.abspath(__file__))

# --------------------------------------------------------------------------
# primitive SDF (tutte vettoriali su array X, Y, Z)
# --------------------------------------------------------------------------


def smin(a, b, k):
    """Unione morbida: fonde due solidi con raccordo di raggio ~k."""
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1.0 - h) + a * h - k * h * (1.0 - h)


def smax(a, b, k):
    """Intersezione morbida."""
    return -smin(-a, -b, k)


def ssub(a, b, k):
    """Sottrazione morbida: toglie b da a."""
    return smax(a, -b, k)


def sd_sphere(X, Y, Z, c, r):
    dx = X - c[0]
    dy = Y - c[1]
    dz = Z - c[2]
    return np.sqrt(dx * dx + dy * dy + dz * dz) - r


def sd_ellipsoid(X, Y, Z, c, r):
    dx = (X - c[0]) / r[0]
    dy = (Y - c[1]) / r[1]
    dz = (Z - c[2]) / r[2]
    k0 = np.sqrt(dx * dx + dy * dy + dz * dz)
    k1 = np.sqrt((dx / r[0]) ** 2 + (dy / r[1]) ** 2 + (dz / r[2]) ** 2)
    k1 = np.maximum(k1, 1e-9)
    return k0 * (k0 - 1.0) / k1


def sd_capsule(X, Y, Z, a, b, r):
    ax, ay, az = a
    bx, by, bz = b
    pax = X - ax
    pay = Y - ay
    paz = Z - az
    bax = bx - ax
    bay = by - ay
    baz = bz - az
    denom = bax * bax + bay * bay + baz * baz
    denom = denom if denom > 1e-9 else 1e-9
    t = np.clip((pax * bax + pay * bay + paz * baz) / denom, 0.0, 1.0)
    dx = pax - bax * t
    dy = pay - bay * t
    dz = paz - baz * t
    return np.sqrt(dx * dx + dy * dy + dz * dz) - r


def sd_box(X, Y, Z, c, half, round_r=0.0):
    qx = np.abs(X - c[0]) - half[0] + round_r
    qy = np.abs(Y - c[1]) - half[1] + round_r
    qz = np.abs(Z - c[2]) - half[2] + round_r
    outside = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2 + np.maximum(qz, 0) ** 2)
    inside = np.minimum(np.maximum(qx, np.maximum(qy, qz)), 0.0)
    return outside + inside - round_r


# --------------------------------------------------------------------------
# testa: costruita in coordinate locali, poi ruotata (sguardo di lato)
# --------------------------------------------------------------------------

HEAD_C = (2.0, 0.0, 111.0)      # centro testa nel mondo (mm)
HEAD_TILT = np.radians(-7.0)    # mento verso l'alto (rotazione attorno a X)
HEAD_TURN = np.radians(-12.0)   # testa girata di lato (attorno a Z)


def head_local(X, Y, Z):
    """Riporta i punti nel sistema della testa (rotazione inversa)."""
    x = X - HEAD_C[0]
    y = Y - HEAD_C[1]
    z = Z - HEAD_C[2]
    ct, st = np.cos(HEAD_TILT), np.sin(HEAD_TILT)
    y1 = ct * y + st * z
    z1 = -st * y + ct * z
    cy, sy = np.cos(HEAD_TURN), np.sin(HEAD_TURN)
    x2 = cy * x + sy * y1
    y2 = -sy * x + cy * y1
    return x2, y2, z1


def hair_sdf(X, Y, Z):
    """Capelli: guscio spesso sul cranio, crocchia, ciocche e riccioli."""
    # guscio cave (calotta spessa ~2.5 mm)
    shell = sd_ellipsoid(X, Y, Z, (0.0, 2.5, 3.0), (19.6, 21.2, 22.8))
    inner = sd_ellipsoid(X, Y, Z, (0.0, 2.5, 3.0), (17.2, 18.8, 20.4))
    d = smax(shell, -inner, 1.2)

    # si apre la finestra del viso (linea di attaccatura dei capelli)
    face_cut = sd_box(X, Y, Z, (0.0, -30.0, -6.0), (26.0, 17.0, 12.0), round_r=4.0)
    d = ssub(d, face_cut, 1.5)

    # frangia mossa sulla fronte
    for i in range(7):
        t = -1.0 + 2.0 * i / 6.0
        fx = 12.0 * t
        fy = -14.0 - 2.6 * (1.0 - abs(t))
        fz = 5.0 + 2.4 * np.cos(2.6 * t) - 1.2 * abs(t)
        d = smin(d, sd_sphere(X, Y, Z, (fx, fy, fz), 3.5), 1.8)

    # crocchia posteriore
    d = smin(d, sd_ellipsoid(X, Y, Z, (0.0, 18.6, 7.0), (9.4, 7.4, 7.8)), 2.5)
    d = smin(d, sd_sphere(X, Y, Z, (0.0, 21.0, 12.0), 5.2), 2.5)
    for i in range(3):
        ang = np.radians(-60.0 + 60.0 * i)
        d = smin(
            d,
            sd_sphere(X, Y, Z, (7.4 * np.sin(ang), 19.0 + 4.0 * np.cos(ang), 2.0), 3.6),
            1.8,
        )

    # massa di capelli che scende sulla nuca
    d = smin(d, sd_capsule(X, Y, Z, (0.0, 12.0, -2.0), (0.0, 13.5, -16.0), 8.2), 3.0)

    # riccioli sul bordo della calotta
    rng = np.random.default_rng(7)
    for i in range(15):
        ang = np.radians(38.0 + 284.0 * i / 14.0)
        rad = 19.2 + rng.uniform(-0.8, 0.8)
        cx = rad * np.sin(ang)
        cy = rad * np.cos(ang) * 0.95 + 2.0
        if cy < -8.0:      # niente riccioli sulla faccia
            continue
        cz = 13.0 - 24.0 * (i / 14.0) + rng.uniform(-1.2, 1.2)
        d = smin(d, sd_sphere(X, Y, Z, (cx, cy, cz), 4.2 + rng.uniform(-0.5, 0.8)), 1.6)

    return d


def head_sdf(X, Y, Z):
    """Testa di Proserpina: cranio, volto, tratti, capelli."""
    lx, ly, lz = head_local(X, Y, Z)

    # cranio, fronte, zigomi
    d = sd_ellipsoid(lx, ly, lz, (0.0, 1.0, 1.0), (17.4, 19.0, 21.8))
    d = smin(d, sd_ellipsoid(lx, ly, lz, (0.0, -7.0, 8.6), (13.6, 11.4, 11.6)), 5.0)
    for sx in (-1.0, 1.0):
        d = smin(d, sd_sphere(lx, ly, lz, (sx * 9.4, -9.6, -3.4), 6.1), 4.0)
    # mascella e mento
    d = smin(d, sd_ellipsoid(lx, ly, lz, (0.0, -6.2, -8.6), (12.2, 12.4, 10.4)), 5.0)
    d = smin(d, sd_sphere(lx, ly, lz, (0.0, -11.8, -15.2), 5.4), 3.0)

    # naso: dorso, punta, ali
    d = smin(d, sd_capsule(lx, ly, lz, (0.0, -16.0, 4.8), (0.0, -17.9, 0.4), 2.1), 2.2)
    d = smin(d, sd_sphere(lx, ly, lz, (0.0, -18.8, -2.4), 2.8), 1.6)
    for sx in (-1.0, 1.0):
        d = smin(d, sd_sphere(lx, ly, lz, (sx * 2.7, -17.7, -3.3), 1.7), 1.6)

    # sopracciglia (separate)
    for sx in (-1.0, 1.0):
        d = smin(d, sd_capsule(lx, ly, lz, (sx * 3.0, -16.6, 4.6), (sx * 10.2, -15.8, 4.0), 1.6), 2.0)

    # occhi: cavità, bulbo, palpebre
    for sx in (-1.0, 1.0):
        d = ssub(d, sd_ellipsoid(lx, ly, lz, (sx * 7.2, -15.5, 0.8), (5.2, 4.0, 3.4)), 1.6)
        d = smin(d, sd_sphere(lx, ly, lz, (sx * 7.2, -14.9, 0.7), 3.3), 1.0)
        d = smin(d, sd_capsule(lx, ly, lz, (sx * 3.4, -17.5, 2.4), (sx * 10.6, -16.4, 2.2), 1.6), 1.2)
        d = smin(d, sd_capsule(lx, ly, lz, (sx * 3.8, -17.7, -1.3), (sx * 10.4, -16.6, -1.2), 1.4), 1.2)

    # bocca: labbro superiore, inferiore, rima
    d = smin(d, sd_ellipsoid(lx, ly, lz, (0.0, -18.8, -7.6), (6.2, 3.0, 1.9)), 2.2)
    d = smin(d, sd_ellipsoid(lx, ly, lz, (0.0, -19.0, -10.4), (5.2, 2.9, 2.1)), 2.2)
    d = ssub(d, sd_capsule(lx, ly, lz, (-5.4, -19.6, -9.2), (5.4, -19.6, -9.2), 0.9), 0.8)

    # orecchie
    for sx in (-1.0, 1.0):
        d = smin(d, sd_ellipsoid(lx, ly, lz, (sx * 17.0, 1.0, -1.0), (2.6, 5.2, 7.0)), 2.6)

    # collo (in coordinate locali, scende verso il busto)
    d = smin(d, sd_capsule(lx, ly, lz, (0.0, 2.0, -16.0), (1.0, 6.0, -34.0), 11.0), 6.0)

    # capelli
    d = smin(d, hair_sdf(lx, ly, lz), 3.0)
    return d


# --------------------------------------------------------------------------
# busto: piedistallo, spalle, petto, panneggio
# --------------------------------------------------------------------------


BUST_PROFILE_Z = np.array([14.0, 20.0, 28.0, 36.0, 44.0, 52.0, 58.0, 63.0, 67.0, 72.0, 78.0])
BUST_PROFILE_R = np.array([21.0, 22.0, 23.6, 24.6, 25.6, 27.0, 28.2, 27.0, 22.0, 16.0, 12.0])


def bust_sdf(X, Y, Z):
    """Busto a profilo di rivoluzione: taglio, petto, spalle, panneggio."""
    # piedistallo
    d = sd_box(X, Y, Z, (0.0, 0.0, 6.5), (32.0, 32.0, 6.5), round_r=2.4)

    # corpo: sezione ellittica (più stretto in profondità) con pieghe radiali
    r = np.interp(Z, BUST_PROFILE_Z, BUST_PROFILE_R)
    theta = np.arctan2(Y, X)
    fold_amp = 1.9 * np.clip((74.0 - Z) / 34.0, 0.0, 1.0)
    fold = fold_amp * (np.sin(4.0 * theta + 0.035 * Z) + 0.4 * np.sin(2.0 * theta - 0.05 * Z))
    rho = np.sqrt(X * X + (Y / 0.72) ** 2) - (r + fold)
    body = rho * 0.72
    body = np.maximum(body, 12.0 - Z)      # affonda nel piedistallo (nessuna fessura)
    body = np.maximum(body, Z - 78.0)      # taglio sotto il collo

    # incavi delle clavicole
    for sx in (-1.0, 1.0):
        body = ssub(
            body,
            sd_capsule(X, Y, Z, (sx * 4.0, -13.0, 72.0), (sx * 17.0, -9.0, 70.0), 2.0),
            3.0,
        )

    d = smin(d, body, 2.0)

    # collo che sale verso la testa
    d = smin(d, sd_capsule(X, Y, Z, (0.0, 1.0, 74.0), (2.0, 1.0, 96.0), 11.0), 5.0)
    return d


def statue_sdf(X, Y, Z):
    d = bust_sdf(X, Y, Z)
    d = smin(d, head_sdf(X, Y, Z), 6.0)
    return d


# --------------------------------------------------------------------------
# mesh: marching cubes -> STL binario
# --------------------------------------------------------------------------


def build_mesh(spacing):
    x = np.arange(-42.0, 42.0, spacing, dtype=np.float32)
    y = np.arange(-42.0, 42.0, spacing, dtype=np.float32)
    z = np.arange(-3.0, 152.0, spacing, dtype=np.float32)
    X, Y, Z = np.meshgrid(x, y, z, indexing="ij")

    vol = statue_sdf(X, Y, Z).astype(np.float32)
    del X, Y, Z

    if not (vol.min() < 0 < vol.max()):
        raise RuntimeError("campo SDF degenere: nessun solido")

    # tiene solo il solido principale e riempie le cavità chiuse:
    # il modello deve essere un unico pezzo stampabile, senza gusci interni
    from scipy import ndimage

    solid = vol < 0.0
    labels, count = ndimage.label(solid)
    sizes = np.bincount(labels.ravel())
    sizes[0] = 0
    keep = int(sizes.argmax())
    main_part = labels == keep
    full = ndimage.binary_fill_holes(main_part)

    cleaned = np.where(main_part, vol, np.maximum(vol, spacing * 0.75))
    cleaned = np.where(full & ~main_part, -spacing, cleaned)
    removed = int(solid.sum() - main_part.sum())
    filled = int((full & ~main_part).sum())
    vol = cleaned
    if count > 1:
        print(f"isole rimosse: {count - 1} ({removed} voxel)")
    if filled:
        print(f"cavità chiuse riempite: {filled} voxel")

    verts, faces, _, _ = measure.marching_cubes(vol, level=0.0, spacing=(spacing, spacing, spacing))
    verts[:, 0] += x[0]
    verts[:, 1] += y[0]
    verts[:, 2] += z[0]
    verts -= verts.min(axis=0) * np.array([1.0, 1.0, 0.0])  # centra X/Y, base a z = 0
    verts[:, 2] -= verts[:, 2].min()
    return verts.astype(np.float64), faces.astype(np.int64)


def watertight(faces):
    e = np.vstack([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    e = np.sort(e, axis=1)
    _, counts = np.unique(e, axis=0, return_counts=True)
    return bool(np.all(counts == 2))


def write_stl(path, verts, faces):
    tri = verts[faces]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    ln[ln == 0] = 1.0
    n = n / ln

    rec = np.zeros(len(faces), dtype=[("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    rec["n"] = n
    rec["v"] = tri
    with open(path, "wb") as f:
        f.write(b"Proserpina busto classico - EROSIONE // OCCHIO".ljust(80, b" "))
        f.write(np.uint32(len(faces)).tobytes())
        f.write(rec.tobytes())


def preview(verts, faces, path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    step = max(1, len(faces) // 22000)
    f = faces[::step]

    fig = plt.figure(figsize=(11, 5.2), dpi=100, facecolor="#0b0d10")
    for i, (elev, azim, title) in enumerate([(4, -90, "fronte"), (10, -52, "tre quarti"), (4, 0, "fianco")]):
        ax = fig.add_subplot(1, 3, i + 1, projection="3d", facecolor="#0b0d10")
        ax.plot_trisurf(
            verts[:, 0], verts[:, 1], verts[:, 2],
            triangles=f, color="#d6cec0", shade=True,
            linewidth=0, antialiased=False,
        )
        ax.set_xlim(-62, 62)
        ax.set_ylim(-62, 62)
        ax.set_zlim(0, 150)
        ax.set_box_aspect((1, 1, 1.25))
        ax.view_init(elev=elev, azim=azim)
        ax.set_title(title, fontsize=9, color="#cfd8dd")
        ax.set_axis_off()
    fig.subplots_adjust(left=0.0, right=1.0, bottom=0.0, top=0.94)
    fig.savefig(path, facecolor="#0b0d10")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spacing", type=float, default=1.35, help="passo griglia per la versione web (mm)")
    ap.add_argument("--print-spacing", type=float, default=0.6, help="passo griglia per la versione stampabile (mm)")
    ap.add_argument("--no-print", action="store_true", help="salta la versione ad alta risoluzione")
    ap.add_argument("--no-preview", action="store_true")
    ap.add_argument("--out", default=os.path.join(OUT_DIR, "ratto_di_proserpina.stl"))
    args = ap.parse_args()

    t0 = time.time()
    verts, faces = build_mesh(args.spacing)
    dt = time.time() - t0

    size = verts.max(axis=0) - verts.min(axis=0)
    ok = watertight(faces)
    write_stl(args.out, verts, faces)

    print(f"web: vertici={len(verts)} triangoli={len(faces)} tempo={dt:.1f}s")
    print(f"dimensioni={size[0]:.1f} x {size[1]:.1f} x {size[2]:.1f} mm  watertight={ok}")
    print(f"STL: {args.out} ({os.path.getsize(args.out)/1024/1024:.2f} MB)")

    if not args.no_preview:
        png = os.path.join(OUT_DIR, "anteprima_proserpina.png")
        preview(verts, faces, png)
        print(f"anteprima: {png}")

    if not args.no_print:
        out_print = os.path.join(OUT_DIR, "ratto_di_proserpina_stampa.stl")
        t1 = time.time()
        pv, pf = build_mesh(args.print_spacing)
        psize = pv.max(axis=0) - pv.min(axis=0)
        pok = watertight(pf)
        write_stl(out_print, pv, pf)
        print(
            f"stampa: triangoli={len(pf)} tempo={time.time() - t1:.1f}s "
            f"dimensioni={psize[0]:.1f} x {psize[1]:.1f} x {psize[2]:.1f} mm watertight={pok}"
        )
        print(f"STL: {out_print} ({os.path.getsize(out_print)/1024/1024:.2f} MB)")


if __name__ == "__main__":
    main()
