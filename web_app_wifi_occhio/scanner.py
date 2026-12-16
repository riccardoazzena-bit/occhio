#!/usr/bin/env python3
"""Scansione ARP della subnet locale per OCCHIO - Rete.

Versione elaborata: oltre a IP/MAC/produttore, tiene traccia di
prima/ultima visita per dispositivo e espone info di rete del server.
"""

import ipaddress
import platform
import re
import subprocess
import threading
import time
import socket
from concurrent.futures import ThreadPoolExecutor

IS_WINDOWS = platform.system() == "Windows"


# OUI (primi 3 byte MAC) -> produttore
VENDORS = {
    "AC:37:43": "Apple", "B8:E8:56": "Apple", "D0:52:A8": "Apple",
    "F0:18:98": "Apple", "C8:2F:65": "Apple", "DC:A6:32": "Apple",
    "70:56:81": "Apple", "A4:5E:60": "Apple", "38:F9:E9": "Apple",
    "18:65:90": "Apple", "8C:85:90": "Apple", "28:CF:DA": "Apple",
    "60:33:4B": "Apple", "30:52:CB": "Apple", "48:A6:B8": "Apple",
    "B4:FB:E4": "Apple", "74:C6:3B": "Apple", "4C:66:41": "Apple",
    "54:4E:90": "Apple", "58:94:6B": "Apple", "00:1B:63": "Apple",
    "00:1C:B3": "Apple", "00:1D:4F": "Apple", "00:1E:C2": "Apple",
    "00:1F:5B": "Apple", "00:1F:F3": "Apple", "00:21:E9": "Apple",
    "00:22:41": "Apple", "00:23:12": "Apple", "00:23:32": "Apple",
    "00:23:6C": "Apple", "00:23:DF": "Apple", "00:25:00": "Apple",
    "00:25:4B": "Apple", "00:26:08": "Apple", "00:26:4A": "Apple",
    "00:26:B0": "Apple", "00:26:BB": "Apple", "00:27:13": "Apple",
    "00:27:22": "Apple", "00:27:F6": "Apple", "00:30:65": "Apple",
    "00:30:8C": "Apple", "00:3E:E1": "Apple", "00:50:E4": "Apple",
    "00:A0:40": "Apple", "00:A0:86": "Apple", "00:AB:29": "Apple",
    "00:D0:59": "Apple", "08:00:07": "Apple", "08:74:02": "Apple",
    "0C:74:C6": "Apple", "10:40:F3": "Apple", "10:93:E9": "Apple",
    "10:DD:B1": "Apple", "14:10:9F": "Apple", "14:22:DB": "Apple",
    "18:AF:61": "Apple", "1C:1B:0D": "Apple", "1C:36:BB": "Apple",
    "1C:50:0E": "Apple", "1C:AB:A2": "Apple", "1C:F7:BC": "Apple",
    "20:73:66": "Apple", "24:0B:2A": "Apple", "24:41:8C": "Apple",
    "24:AB:81": "Apple", "28:28:5D": "Apple", "28:5A:EB": "Apple",
    "28:6A:B8": "Apple", "28:CF:E9": "Apple", "2C:33:61": "Apple",
    "30:5A:3A": "Apple", "34:08:D4": "Apple", "34:15:9E": "Apple",
    "34:C0:59": "Apple", "38:C8:5C": "Apple", "3C:07:54": "Apple",
    "3C:A0:67": "Apple", "3C:A4:DB": "Apple", "3C:D9:8B": "Apple",
    "40:6C:8F": "Apple", "40:A6:D9": "Apple", "44:BD:5B": "Apple",
    "48:69:DA": "Apple", "4C:57:CA": "Apple", "50:7A:55": "Apple",
    "54:9F:35": "Apple", "58:B0:35": "Apple", "5C:51:88": "Apple",
    "60:C5:47": "Apple", "64:09:B8": "Apple", "64:66:B3": "Apple",
    "68:96:7B": "Apple", "6C:40:08": "Apple", "70:10:6F": "Apple",
    "74:29:AF": "Apple", "78:31:0C": "Apple", "78:4F:43": "Apple",
    "7C:61:93": "Apple", "7C:AB:E0": "Apple", "80:92:9F": "Apple",
    "84:38:38": "Apple", "8C:2D:AA": "Apple", "8C:58:77": "Apple",
    "90:27:E4": "Apple", "90:84:0D": "Apple", "90:B1:1C": "Apple",
    "94:94:26": "Apple", "98:01:A7": "Apple", "98:5A:EB": "Apple",
    "9C:20:7B": "Apple", "9C:A3:BA": "Apple", "A0:88:69": "Apple",
    "A0:CE:C8": "Apple", "A2:D0:C8": "Apple", "A4:83:E7": "Apple",
    "A8:20:66": "Apple", "A8:66:7F": "Apple", "AC:DE:48": "Apple",
    "B0:C5:CA": "Apple", "B4:B5:2F": "Apple", "B8:CA:3A": "Apple",
    "BC:3B:AF": "Apple", "C0:56:27": "Apple", "C4:2C:03": "Apple",
    "C4:6E:1F": "Apple", "C8:2A:14": "Apple", "CC:20:E8": "Apple",
    "D0:05:FE": "Apple", "D0:23:DB": "Apple", "D4:6A:6A": "Apple",
    "D4:9A:20": "Apple", "D8:CF:9C": "Apple", "DC:2B:2A": "Apple",
    "DC:47:A2": "Apple", "DC:C7:C7": "Apple", "E0:99:89": "Apple",
    "E0:B9:A5": "Apple", "E4:CE:8F": "Apple", "E8:06:88": "Apple",
    "EC:35:86": "Apple", "F4:0F:24": "Apple", "F4:B7:E0": "Apple",
    "F8:1E:DF": "Apple", "F8:E7:1E": "Apple", "FC:25:3F": "Apple",
    "FC:F5:28": "Apple",

    "DC:A6:32": "Samsung", "30:39:26": "Samsung", "5C:CF:7F": "Samsung",
    "84:38:35": "Samsung", "D8:96:95": "Samsung", "00:16:6B": "Samsung",
    "00:1B:21": "Samsung", "00:1E:7C": "Samsung", "00:21:19": "Samsung",
    "00:22:52": "Samsung", "00:23:18": "Samsung", "00:24:54": "Samsung",
    "00:26:B6": "Samsung", "00:27:14": "Samsung", "00:27:25": "Samsung",
    "00:27:E9": "Samsung", "00:28:83": "Samsung", "00:28:E0": "Samsung",
    "00:2C:64": "Samsung", "00:50:B6": "Samsung", "00:60:6D": "Samsung",
    "00:A0:F4": "Samsung", "00:C0:CA": "Samsung", "00:E0:4C": "Samsung",
    "04:27:58": "Samsung", "08:20:9A": "Samsung", "0C:5B:3F": "Samsung",
    "10:68:3F": "Samsung", "10:85:69": "Samsung", "14:58:D0": "Samsung",
    "18:04:59": "Samsung", "18:67:B3": "Samsung", "1C:4D:70": "Samsung",
    "1C:7E:E5": "Samsung", "20:16:D8": "Samsung", "20:42:68": "Samsung",
    "24:0B:2A": "Samsung", "24:29:7C": "Samsung", "24:A0:74": "Samsung",
    "28:F0:76": "Samsung", "2C:54:CF": "Samsung", "34:23:BA": "Samsung",
    "34:75:C7": "Samsung", "38:2C:4A": "Samsung", "3C:84:26": "Samsung",
    "40:16:97": "Samsung", "44:7B:3F": "Samsung", "48:59:CB": "Samsung",
    "4C:C9:14": "Samsung", "50:7F:9D": "Samsung", "54:BE:73": "Samsung",
    "58:7D:3E": "Samsung", "5C:49:79": "Samsung", "60:01:94": "Samsung",
    "60:67:20": "Samsung", "64:BC:0C": "Samsung", "68:FF:7B": "Samsung",
    "70:66:55": "Samsung", "74:AC:B9": "Samsung", "78:32:CB": "Samsung",
    "7C:DF:A1": "Samsung", "80:5A:3A": "Samsung", "84:94:66": "Samsung",
    "88:C9:D0": "Samsung", "8C:AE:4C": "Samsung", "90:2B:34": "Samsung",
    "94:C6:FB": "Samsung", "98:E7:43": "Samsung", "9C:D6:43": "Samsung",
    "A0:21:B5": "Samsung", "A4:5D:36": "Samsung", "A8:5E:44": "Samsung",
    "AC:3D:1E": "Samsung", "B0:95:89": "Samsung", "B4:37:73": "Samsung",
    "B8:27:EB": "Samsung", "BC:2D:4A": "Samsung", "C0:25:59": "Samsung",
    "C4:17:FE": "Samsung", "C8:2A:14": "Samsung", "CC:B2:55": "Samsung",
    "D0:0D:B1": "Samsung", "D4:61:94": "Samsung", "D8:50:8E": "Samsung",
    "DC:8E:61": "Samsung", "E0:41:36": "Samsung", "E4:9E:12": "Samsung",
    "E8:94:56": "Samsung", "EC:1F:72": "Samsung", "F0:08:F1": "Samsung",
    "F0:79:59": "Samsung", "F4:0E:17": "Samsung", "F4:E8:99": "Samsung",
    "F8:1A:B2": "Samsung", "FC:AA:14": "Samsung",

    "F8:1E:DF": "Xiaomi", "D0:CF:5E": "Xiaomi", "A4:5D:36": "Xiaomi",
    "2C:33:61": "Xiaomi", "54:EF:46": "Xiaomi", "9C:DC:71": "Xiaomi",
    "C4:E9:0A": "Xiaomi", "E8:06:88": "Xiaomi",

    "3C:5A:B4": "Google", "54:60:C9": "Google", "70:B3:D5": "Google",
    "EC:1A:D0": "Google", "F0:04:27": "Google",

    "B8:27:EB": "Raspberry Pi", "DC:A6:32": "Raspberry Pi",
    "E4:5F:01": "Raspberry Pi",

    "D4:6A:6A": "Espressif", "18:FE:34": "Espressif",
    "30:AE:A4": "Espressif", "24:0A:C4": "Espressif",
    "60:01:94": "Espressif", "5C:CF:7F": "Espressif",

    "00:1E:C2": "Intel", "00:1B:21": "Intel", "00:21:5D": "Intel",
    "00:23:12": "Intel", "00:25:00": "Intel", "00:26:5E": "Intel",
    "3C:A9:F4": "Intel", "40:25:C2": "Intel", "84:A8:E4": "Intel",
    "C4:E9:0A": "Intel",

    "00:50:56": "VMware", "00:0C:29": "VMware", "00:05:69": "VMware",
    "08:00:27": "VirtualBox",
    "14:20:5E": "Apple", "3C:22:FB": "Apple", "58:1F:AA": "Apple",
    "A8:5E:45": "Apple", "AC:BC:32": "Apple", "D4:61:9D": "Apple",
    "04:4E:ED": "Apple", "00:1E:65": "Apple",
    "0C:BC:A3": "Samsung", "1C:1E:BF": "Samsung", "24:0A:9C": "Samsung",
    "34:38:C8": "Samsung", "4C:49:E3": "Samsung", "50:1A:C5": "Samsung",
    "5C:95:AE": "Samsung", "88:DA:1A": "Samsung", "9C:4E:A7": "Samsung",
    "B0:35:9F": "Samsung", "B8:78:2E": "Samsung", "BC:67:1C": "Samsung",
    "E0:4F:8A": "Samsung", "F0:5C:F2": "Samsung", "FC:3F:DB": "Samsung",
    "20:46:80": "Espressif", "28:24:6A": "Espressif", "40:91:51": "Espressif",
    "EC:FA:BC": "Espressif",
    "30:07:4D": "Xiaomi", "70:3F:0E": "Xiaomi", "E8:9F:80": "Xiaomi",
    "CC:08:FB": "Google", "D0:03:4B": "Google", "F4:F5:D8": "Google",
    "54:35:30": "Huawei", "A0:71:3F": "Huawei",
    "C0:EE:FB": "OnePlus", "80:E4:DA": "Sony",
}


def run(cmd, timeout=8):
    try:
        out = subprocess.check_output(cmd, shell=True, stderr=subprocess.DEVNULL,
                                      timeout=timeout, text=True)
        return out
    except Exception:
        return ""


def _run_args(args, timeout=3):
    try:
        return subprocess.run(
            args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=timeout, check=False, text=True,
        ).stdout
    except Exception:
        return ""


def _parse_netmask(raw_ifconfig):
    m = re.search(r"netmask\s+(0x[0-9a-fA-F]+)", raw_ifconfig)
    if m:
        return str(ipaddress.IPv4Address(int(m.group(1), 16)))
    m = re.search(r"netmask\s+(\d+\.\d+\.\d+\.\d+)", raw_ifconfig)
    if m:
        return m.group(1)
    return ""


def _looks_like_mask(value):
    """True se la stringa è una netmask IPv4 contigua (es. 255.255.255.0)."""
    try:
        n = int(ipaddress.IPv4Address(value))
    except ValueError:
        return False
    inverted = (~n) & 0xFFFFFFFF
    return (inverted & (inverted + 1)) == 0


def _windows_interface_info():
    """IP locale, netmask, MAC e gateway dell'interfaccia attiva su Windows."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
    except Exception:
        return "", None, None, None, "", ""
    if not ip or ip.startswith("127."):
        return "", None, None, None, "", ""

    mask = ""
    gateway = ""
    raw = _run_args(["ipconfig"], timeout=6)
    for block in re.split(r"\r?\n\s*\r?\n", raw):
        if ip not in block:
            continue
        for cand in re.findall(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", block):
            if cand != ip and _looks_like_mask(cand):
                mask = cand
                break
        # il router/hotspot (default gateway) non è un dispositivo collegato.
        # Su Windows può essere elencato dopo l'IPv6 su una riga successiva.
        gi = block.find("Gateway predefinito")
        if gi < 0:
            gi = block.find("Default Gateway")
        if gi >= 0:
            mg = re.search(r"\b(\d{1,3}(?:\.\d{1,3}){3})\b", block[gi:])
            if mg:
                gateway = mg.group(1)
        if mask:
            break

    try:
        net = ipaddress.IPv4Network(f"{ip}/{mask}", strict=False)
    except ValueError:
        net = ipaddress.IPv4Network(f"{ip}/24", strict=False)
    mask = str(net.netmask)

    own_mac = ""
    for other_ip, mac in arp_table().items():
        if other_ip == ip:
            own_mac = mac
            break

    return "Wi-Fi/Ethernet", ip, mask, net, own_mac, gateway


def _active_interface_info():
    """Rileva interfaccia attiva (en1, en0, ...), IP locale, netmask, network e MAC."""
    if IS_WINDOWS:
        return _windows_interface_info()

    candidates = ["en1", "en0", "en2", "en3", "en4", "bridge0"]
    route_out = _run_args(["route", "-n", "get", "default"])
    gateway = ""
    m_gw = re.search(r"gateway:\s*(\d+\.\d+\.\d+\.\d+)", route_out)
    if m_gw:
        gateway = m_gw.group(1)
    m_if = re.search(r"interface:\s*(\S+)", route_out)
    if m_if:
        iface = m_if.group(1)
        candidates = [iface] + [c for c in candidates if c != iface]

    for iface in candidates:
        ip = _run_args(["ipconfig", "getifaddr", iface]).strip()
        raw = _run_args(["ifconfig", iface])
        if not ip:
            m_ip = re.search(r"inet\s+(\d+\.\d+\.\d+\.\d+)", raw)
            if m_ip and not m_ip.group(1).startswith("127."):
                ip = m_ip.group(1)
        if not ip:
            continue
        mask = _run_args(["ipconfig", "getoption", iface, "subnet_mask"]).strip()
        if not mask:
            mask = _parse_netmask(raw) or "255.255.255.0"
        try:
            net = ipaddress.IPv4Network(f"{ip}/{mask}", strict=False)
        except ValueError:
            net = ipaddress.IPv4Network(f"{ip}/24", strict=False)
            mask = str(net.netmask)
        m_mac = re.search(r"ether\s+([0-9a-fA-F:]{11,17})", raw)
        own_mac = _normalize_mac(m_mac.group(1)) if m_mac else ""
        return iface, ip, mask, net, own_mac, gateway

    # Fallback generico via socket UDP
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        net = ipaddress.IPv4Network(f"{ip}/24", strict=False)
        return "", ip, "255.255.255.0", net, "", gateway
    except Exception:
        return "", None, None, None, "", ""


def get_local_ip():
    """Ritorna l'IP primario del Mac sull'interfaccia attiva."""
    _, ip, _, _, _, _ = _active_interface_info()
    return ip


def get_subnet_mask():
    _, _, mask, _, _, _ = _active_interface_info()
    return mask or "255.255.255.0"


def get_subnet_hosts():
    """Lista di IP host da scansionare (limite pratico /24)."""
    iface, ip, mask, net, own_mac, gateway = _active_interface_info()
    if not ip or not net:
        return None
    hosts = [str(h) for h in net.hosts()]
    if len(hosts) > 254:
        sub24 = ipaddress.IPv4Network(f"{ip}/24", strict=False)
        hosts = [str(h) for h in sub24.hosts()]
    return hosts, ip, mask, net, own_mac, iface, gateway


def _normalize_mac(mac):
    parts = mac.strip().replace("-", ":").split(":")
    if len(parts) != 6:
        return ""
    try:
        return ":".join(f"{int(p, 16):02X}" for p in parts)
    except ValueError:
        return ""


def vendor(mac):
    norm = _normalize_mac(mac) or mac.upper().replace("-", ":")
    oui = norm[:8]
    return VENDORS.get(oui, "Sconosciuto")


def arp_table():
    if IS_WINDOWS:
        out = _run_args(["arp", "-a"], timeout=5)
        pattern = r"^\s*(\d+\.\d+\.\d+\.\d+)\s+([0-9A-Fa-f]{2}(?:-[0-9A-Fa-f]{2}){5})\s+\S"
    else:
        out = _run_args(["arp", "-a", "-n"], timeout=5)
        pattern = r"\(?(\d+\.\d+\.\d+\.\d+)\)?\s+at\s+([0-9A-Fa-f:-]{11,17})\s+on\b"
    res = {}
    for line in out.splitlines():
        m = re.search(pattern, line)
        if not m:
            continue
        ip = m.group(1)
        mac = _normalize_mac(m.group(2))
        if not mac or mac == "FF:FF:FF:FF:FF:FF":
            continue
        # Ignora indirizzi multicast MAC (bit I/G = 1 nel primo byte)
        if int(mac[:2], 16) & 1:
            continue
        res[ip] = mac
    return res


class DeviceTracker:
    """Tiene memoria di prima/ultima visita per MAC."""

    def __init__(self):
        self.table = {}  # mac -> {first_seen, last_seen, count}

    def touch(self, mac, now_str):
        mac = mac.upper()
        if mac not in self.table:
            self.table[mac] = {"first_seen": now_str, "count": 0}
        self.table[mac]["last_seen"] = now_str
        self.table[mac]["count"] += 1

    def get(self, mac):
        return self.table.get(mac.upper(), {"first_seen": "-", "last_seen": "-", "count": 0})

    def all(self):
        return self.table


tracker = DeviceTracker()


def _ping_host(ip):
    if IS_WINDOWS:
        cmd = ["ping", "-n", "1", "-w", "400", ip]
    else:
        cmd = ["ping", "-c", "1", "-W", "400", ip]
    try:
        subprocess.run(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=2,
        )
    except Exception:
        pass


def scan_network():
    res = get_subnet_hosts()
    if not res:
        return {
            "devices": [],
            "count": 0,
            "unknown": 0,
            "subnet": None,
            "server_ip": get_local_ip(),
            "mask": None,
            "scan_ts": time.strftime("%Y-%m-%d %H:%M:%S"),
            "error": "subnet non rilevata",
        }

    hosts, server_ip, mask, net, own_mac, _, gateway = res

    with ThreadPoolExecutor(max_workers=64) as pool:
        list(pool.map(_ping_host, hosts))

    now_str = time.strftime("%Y-%m-%d %H:%M:%S")
    table = arp_table()
    devices = []
    for ip, mac in table.items():
        try:
            if ipaddress.IPv4Address(ip) not in net:
                continue
        except ValueError:
            continue
        if own_mac and mac == own_mac:
            continue
        if ip == server_ip or (gateway and ip == gateway):
            continue
        tracker.touch(mac, now_str)
        info = tracker.get(mac)
        devices.append({
            "ip": ip,
            "mac": mac,
            "vendor": vendor(mac),
            "status": "Online",
            "seen": now_str,
            "first_seen": info["first_seen"],
            "last_seen": info["last_seen"],
            "times_seen": info["count"],
            "signal": "N/D",  # ARP non fornisce RSSI
        })
    devices.sort(key=lambda d: [int(x) for x in d["ip"].split(".")])

    unknown = sum(1 for d in devices if d["vendor"] == "Sconosciuto")
    return {
        "devices": devices,
        "count": len(devices),
        "unknown": unknown,
        "subnet": str(net),
        "server_ip": server_ip,
        "mask": mask,
        "scan_ts": now_str,
        "error": None,
    }


if __name__ == "__main__":
    import json
    print(json.dumps(scan_network(), ensure_ascii=False, indent=2))
