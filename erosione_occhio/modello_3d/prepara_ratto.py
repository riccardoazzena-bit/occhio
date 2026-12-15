#!/usr/bin/env python3
"""Ratto di Proserpina (scansione) per EROSIONE // OCCHIO.

Prende la scansione STL dell'opera di Gian Lorenzo Bernini e ne ricava le
due versioni usate dal progetto, normalizzate e pronte all'uso:

    ratto_di_proserpina.stl         versione per la scena WebGL
    ratto_di_proserpina_stampa.stl  versione per la stampa 3D

Sorgente:
    "The Rape of Proserpina Low Poly" di simone (Printables, modello 1166474),
    ricavato da una scansione 3D dell'originale. Licenza CC BY-NC 4.0:
    attribuzione obbligatoria, uso non commerciale.

Il modello di partenza è già un solido chiuso e connesso: qui viene solo
riscalato (altezza di stampa), centrato sull'asse Z e appoggiato a z = 0,
poi riscritto in STL binario con normali ricalcolate.

Uso:
    python prepara_ratto.py --input percorso/della/scansione.stl
    python prepara_ratto.py --input ... --altezza 150
"""

import argparse
import os
import struct

import numpy as np

OUT_DIR = os.path.dirname(os.path.abspath(__file__))


# --------------------------------------------------------------------------
# lettura / scrittura STL binario
# --------------------------------------------------------------------------


def leggi_stl(percorso):
    """Legge un STL binario e restituisce i triangoli come array (n, 3, 3)."""
    with open(percorso, "rb") as f:
        intestazione = f.read(80)
        if len(intestazione) < 80:
            raise ValueError("file troppo corto per essere un STL binario")
        (n,) = struct.unpack("<I", f.read(4))
        dati = np.frombuffer(
            f.read(n * 50),
            dtype=np.dtype([("normale", "<f4", 3), ("vertici", "<f4", (3, 3)), ("attributo", "<u2")]),
        )
    if len(dati) != n:
        raise ValueError("STL troncato: attesi %d triangoli, letti %d" % (n, len(dati)))
    return dati["vertici"].astype(np.float64)


def scrivi_stl(percorso, triangoli):
    """Scrive i triangoli in STL binario con normali ricalcolate."""
    tri = np.asarray(triangoli, dtype=np.float64)
    normali = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    lunghezze = np.linalg.norm(normali, axis=1)
    normali[lunghezze > 0] /= lunghezze[lunghezze > 0, None]
    normali[lunghezze == 0] = 0.0

    record = np.zeros(
        len(tri),
        dtype=np.dtype([("normale", "<f4", 3), ("vertici", "<f4", (3, 3)), ("attributo", "<u2")]),
    )
    record["normale"] = normali
    record["vertici"] = tri
    record["attributo"] = 0

    with open(percorso, "wb") as f:
        f.write(b"Ratto di Proserpina - scansione (Bernini)".ljust(80, b" "))
        f.write(struct.pack("<I", len(record)))
        f.write(record.tobytes())


# --------------------------------------------------------------------------
# controlli geometrici
# --------------------------------------------------------------------------


def statistiche(triangoli):
    """Triangoli, vertici saldati, componenti connesse, volume, bbox."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    vertici = triangoli.reshape(-1, 3)
    chiave = np.round(vertici, 4)
    unici, inversa = np.unique(chiave, axis=0, return_inverse=True)
    facce = inversa.reshape(-1, 3)

    archi = np.vstack([facce[:, [0, 1]], facce[:, [1, 2]], facce[:, [2, 0]]])
    grafo = coo_matrix(
        (np.ones(len(archi)), (archi[:, 0], archi[:, 1])), shape=(len(unici), len(unici))
    )
    componenti, etichette = connected_components(grafo, directed=False)
    dimensioni = np.bincount(etichette)

    v = triangoli.reshape(-1, 3, 3)
    volume = np.sum(np.einsum("ij,ij->i", v[:, 0], np.cross(v[:, 1], v[:, 2]))) / 6.0

    bordi = np.sort(np.vstack([facce[:, [0, 1]], facce[:, [1, 2]], facce[:, [2, 0]]]), axis=1)
    _, conteggi = np.unique(bordi, axis=0, return_counts=True)

    return {
        "triangoli": len(triangoli),
        "vertici": len(unici),
        "componenti": int(componenti),
        "volume_cm3": volume / 1000.0,
        "bordi_aperti": int((conteggi == 1).sum()),
        "bordi_non_manifold": int((conteggi > 2).sum()),
        "bbox": vertici.max(0) - vertici.min(0),
    }


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------


def main():
    parser = argparse.ArgumentParser(description="Prepara le versioni STL del Ratto di Proserpina.")
    parser.add_argument("--input", required=True, help="STL binario della scansione")
    parser.add_argument("--altezza", type=float, default=160.0, help="altezza di stampa in mm")
    args = parser.parse_args()

    triangoli = leggi_stl(args.input)
    print("sorgente: %d triangoli" % len(triangoli))

    # scala: l'opera reale è alta circa 2,5 m, qui interessa una stampa maneggevole
    minimo = triangoli.reshape(-1, 3).min(0)
    massimo = triangoli.reshape(-1, 3).max(0)
    altezza = massimo[2] - minimo[2]
    scala = args.altezza / altezza

    triangoli = (triangoli - minimo) * scala
    # base a z = 0, asse verticale centrato sull'origine
    centro = (triangoli.reshape(-1, 3).max(0)[:2] + triangoli.reshape(-1, 3).min(0)[:2]) / 2.0
    triangoli[:, :, 0] -= centro[0]
    triangoli[:, :, 1] -= centro[1]

    dati = statistiche(triangoli)
    print(
        "triangoli %d, vertici %d, componenti %d, volume %.1f cm3"
        % (dati["triangoli"], dati["vertici"], dati["componenti"], dati["volume_cm3"])
    )
    print(
        "bordi aperti %d, non-manifold %d, bbox %s mm"
        % (dati["bordi_aperti"], dati["bordi_non_manifold"], np.round(dati["bbox"], 1))
    )
    if dati["componenti"] != 1 or dati["bordi_aperti"] or dati["bordi_non_manifold"]:
        raise SystemExit("la mesh non è un solido chiuso e connesso")

    web = os.path.join(OUT_DIR, "ratto_di_proserpina.stl")
    stampa = os.path.join(OUT_DIR, "ratto_di_proserpina_stampa.stl")
    scrivi_stl(web, triangoli)
    scrivi_stl(stampa, triangoli)
    print("scritto:", web)
    print("scritto:", stampa)


if __name__ == "__main__":
    main()
