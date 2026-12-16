#!/usr/bin/env python3
"""Ponte seriale tra EROSIONE // OCCHIO e l'anello LED WS2812.

Legge il numero di dispositivi rilevati dall'app (`/api/status`) e lo invia
alla scheda Arduino su seriale, una riga per volta:

    C:<numero>\\n

Il firmware `firmware/led_anello/led_anello.ino` accende un LED dell'anello
per ogni dispositivo collegato.

Non richiede pyserial: su Windows usa direttamente l'API seriale di sistema
(ctypes). Se pyserial è installato lo preferisce.

Uso:
    python led_bridge.py --list                 # elenca le porte COM
    python led_bridge.py --port COM3            # avvia il ponte
    python led_bridge.py --port COM3 --dry-run  # prova senza scheda

Note:
    - la scheda va collegata via USB e il monitor seriale dell'IDE Arduino
      deve essere chiuso (la porta può essere aperta da un solo programma);
    - baud 115200, 8N1, come nel firmware.
"""

import argparse
import ctypes
import json
import time
import urllib.request

try:  # preferisce pyserial se disponibile
    import serial  # type: ignore
except Exception:  # pragma: no cover - dipende dalla macchina
    serial = None

BAUD = 115200


# --------------------------------------------------------------------------
# porte COM (registro di Windows)
# --------------------------------------------------------------------------


def elenca_porte():
    """Restituisce le porte COM presenti, es. ['COM3', 'COM7']."""
    try:
        import winreg

        chiave = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DEVICEMAP\SERIALCOMM")
        porte = []
        i = 0
        while True:
            try:
                _, valore, _ = winreg.EnumValue(chiave, i)
            except OSError:
                break
            porte.append(str(valore))
            i += 1
        winreg.CloseKey(chiave)
        return sorted(set(porte))
    except Exception:
        return []


# --------------------------------------------------------------------------
# seriale senza dipendenze (Windows, ctypes)
# --------------------------------------------------------------------------


class SerialeWindows:
    """Apre una porta COM e ci scrive byte, usando solo l'API di Windows."""

    GENERIC_READ = 0x80000000
    GENERIC_WRITE = 0x40000000
    OPEN_EXISTING = 3

    class DCB(ctypes.Structure):
        _fields_ = [
            ("DCBlength", ctypes.c_uint32),
            ("BaudRate", ctypes.c_uint32),
            ("fBinary", ctypes.c_uint32, 1),
            ("fParity", ctypes.c_uint32, 1),
            ("fOutxCtsFlow", ctypes.c_uint32, 1),
            ("fOutxDsrFlow", ctypes.c_uint32, 1),
            ("fDtrControl", ctypes.c_uint32, 2),
            ("fDsrSensitivity", ctypes.c_uint32, 1),
            ("fTXContinueOnXoff", ctypes.c_uint32, 1),
            ("fOutX", ctypes.c_uint32, 1),
            ("fInX", ctypes.c_uint32, 1),
            ("fErrorChar", ctypes.c_uint32, 1),
            ("fNull", ctypes.c_uint32, 1),
            ("fRtsControl", ctypes.c_uint32, 2),
            ("fAbortOnError", ctypes.c_uint32, 1),
            ("fDummy2", ctypes.c_uint32, 17),
            ("wReserved", ctypes.c_uint16),
            ("XonLim", ctypes.c_uint16),
            ("XoffLim", ctypes.c_uint16),
            ("ByteSize", ctypes.c_uint8),
            ("Parity", ctypes.c_uint8),
            ("StopBits", ctypes.c_uint8),
            ("XonChar", ctypes.c_char),
            ("XoffChar", ctypes.c_char),
            ("ErrorChar", ctypes.c_char),
            ("EofChar", ctypes.c_char),
            ("EvtChar", ctypes.c_char),
            ("wReserved1", ctypes.c_uint16),
        ]

    def __init__(self, porta, baud=BAUD):
        self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.handle = self.kernel32.CreateFileW(
            "\\\\.\\" + porta,
            self.GENERIC_READ | self.GENERIC_WRITE,
            0,
            None,
            self.OPEN_EXISTING,
            0,
            None,
        )
        if self.handle == -1 or self.handle is None:
            raise OSError("impossibile aprire %s (errore %d)" % (porta, ctypes.get_last_error()))

        dcb = self.DCB()
        dcb.DCBlength = ctypes.sizeof(self.DCB)
        if not self.kernel32.GetCommState(self.handle, ctypes.byref(dcb)):
            self.close()
            raise OSError("GetCommState fallita su %s" % porta)
        dcb.BaudRate = baud
        dcb.ByteSize = 8
        dcb.Parity = 0  # N
        dcb.StopBits = 0  # 1
        dcb.fBinary = 1
        dcb.fParity = 0
        dcb.fOutxCtsFlow = 0
        dcb.fOutxDsrFlow = 0
        dcb.fDtrControl = 1  # DTR_CONTROL_ENABLE
        dcb.fRtsControl = 1  # RTS_CONTROL_ENABLE
        dcb.fOutX = 0
        dcb.fInX = 0
        if not self.kernel32.SetCommState(self.handle, ctypes.byref(dcb)):
            self.close()
            raise OSError("SetCommState fallita su %s" % porta)

    def write(self, testo):
        dati = testo.encode("ascii")
        scritti = ctypes.c_uint32(0)
        ok = self.kernel32.WriteFile(
            self.handle, dati, len(dati), ctypes.byref(scritti), None
        )
        if not ok:
            raise OSError("WriteFile fallita (errore %d)" % ctypes.get_last_error())
        return scritti.value

    def close(self):
        if self.handle not in (-1, None):
            self.kernel32.CloseHandle(self.handle)
            self.handle = -1

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


def apri_seriale(porta, baud=BAUD):
    """Apre la porta con pyserial se c'è, altrimenti con l'API di Windows."""
    if serial is not None:
        return serial.Serial(porta, baud, timeout=0.5)
    return SerialeWindows(porta, baud)


# --------------------------------------------------------------------------
# ponte
# --------------------------------------------------------------------------


def leggi_conteggio(url, timeout=4.0):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        dati = json.loads(r.read().decode("utf-8"))
    return int(dati.get("count") or 0)


def main():
    ap = argparse.ArgumentParser(description="Ponte seriale conteggio dispositivi -> anello LED.")
    ap.add_argument("--port", help="porta seriale, es. COM3 (se omessa, la cerca)")
    ap.add_argument("--url", default="http://localhost:8005/api/status", help="endpoint di stato")
    ap.add_argument("--baud", type=int, default=BAUD, help="velocità seriale (default 115200)")
    ap.add_argument("--interval", type=float, default=2.0, help="intervallo di lettura in secondi")
    ap.add_argument("--list", action="store_true", help="elenca le porte COM e esci")
    ap.add_argument("--dry-run", action="store_true", help="mostra i comandi senza aprire la seriale")
    args = ap.parse_args()

    porte = elenca_porte()
    if args.list:
        print("porte COM trovate:", ", ".join(porte) if porte else "nessuna")
        return

    porta = args.port or (porte[0] if porte else None)
    if not porta and not args.dry_run:
        print("Nessuna porta COM trovata. Collega la scheda Arduino via USB.")
        print("Se la porta non compare, controlla il driver (CH340/FTDI) e il cavo dati.")
        return

    link = None
    if not args.dry_run:
        try:
            link = apri_seriale(porta, args.baud)
            print("seriale aperta:", porta, "a", args.baud, "baud")
        except Exception as err:
            print("impossibile aprire", porta, "-", err)
            return

    ultimo = None
    ultimo_invio = 0.0
    print("ponte attivo:", args.url, "->", porta or "(dry-run)")
    try:
        while True:
            try:
                conteggio = leggi_conteggio(args.url)
            except Exception as err:
                print("lettura stato fallita:", err)
                time.sleep(args.interval)
                continue

            adesso = time.time()
            if conteggio != ultimo or adesso - ultimo_invio > 5.0:
                riga = "C:%d\n" % conteggio
                if args.dry_run:
                    print("[dry-run] invierei:", riga.strip())
                else:
                    link.write(riga)
                    print("inviati %s (dispositivi: %d)" % (riga.strip(), conteggio))
                ultimo = conteggio
                ultimo_invio = adesso

            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nponte fermato")
    finally:
        if link is not None:
            link.close()


if __name__ == "__main__":
    main()
