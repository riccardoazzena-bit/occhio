#!/usr/bin/env python3
"""Scansione ARP della subnet locale per l'installazione EROSIONE / OCCHIO.

Adattato da web_app_wifi_occhio/scanner.py con tracciamento dei nuovi arrivi
(delta tra scansioni successive) per innescare lo sgretolamento della scultura.
"""

import ipaddress
import platform
import re
import socket
import subprocess
import time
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
    "54:4E:90": "Apple", "58:94:6B": "Apple", "14:20:5E": "Apple",
    "3C:22:FB": "Apple", "58:1F:AA": "Apple", "A8:5E:45": "Apple",
    "AC:BC:32": "Apple", "D4:61:9D": "Apple", "04:4E:ED": "Apple",
    "A4:83:E7": "Apple", "F4:0F:24": "Apple", "F8:1E:DF": "Apple",
    "30:39:26": "Samsung", "84:38:35": "Samsung",
    "D8:96:95": "Samsung", "28:F0:76": "Samsung", "34:23:BA": "Samsung",
    "50:7F:9D": "Samsung", "70:66:55": "Samsung", "8C:AE:4C": "Samsung",
    "B0:35:9F": "Samsung", "BC:67:1C": "Samsung", "FC:3F:DB": "Samsung",
    "D0:CF:5E": "Xiaomi", "54:EF:46": "Xiaomi", "9C:DC:71": "Xiaomi",
    "30:07:4D": "Xiaomi", "70:3F:0E": "Xiaomi", "E8:9F:80": "Xiaomi",
    "3C:5A:B4": "Google", "54:60:C9": "Google", "CC:08:FB": "Google",
    "D0:03:4B": "Google", "F4:F5:D8": "Google",
    "B8:27:EB": "Raspberry Pi", "E4:5F:01": "Raspberry Pi",
    "D4:6A:6A": "Espressif", "18:FE:34": "Espressif", "30:AE:A4": "Espressif",
    "24:0A:C4": "Espressif", "60:01:94": "Espressif", "40:91:51": "Espressif",
    "EC:FA:BC": "Espressif", "5C:CF:7F": "Espressif", "A4:CF:12": "Espressif",
    "4C:11:AE": "Espressif", "84:CC:A8": "Espressif", "84:F3:EB": "Espressif",
    "DC:4F:22": "Espressif", "C4:4F:33": "Espressif", "2C:3A:E8": "Espressif",
    "3C:71:BF": "Espressif", "68:C6:3A": "Espressif", "8C:AA:B5": "Espressif",
    "B4:E6:2D": "Espressif", "CC:50:E3": "Espressif", "D8:A0:1D": "Espressif",
    "E8:68:E7": "Espressif", "F4:CF:A2": "Espressif", "7C:9E:BD": "Espressif",
    "80:7D:3A": "Espressif", "A0:20:A6": "Espressif", "D8:BF:C0": "Espressif",
    "3C:61:05": "Espressif", "7C:DF:A1": "Espressif", "E0:98:06": "Espressif",
    "EC:62:60": "Espressif", "08:3A:F2": "Espressif", "1C:9D:C2": "Espressif",
    "24:62:AB": "Espressif", "34:94:54": "Espressif", "38:18:2B": "Espressif",
    "48:3F:DA": "Espressif", "4C:75:25": "Espressif", "58:BF:25": "Espressif",
    "64:B7:08": "Espressif", "68:25:DD": "Espressif", "94:B9:7E": "Espressif",
    "A4:7B:9D": "Espressif", "AC:67:B2": "Espressif", "C8:2B:96": "Espressif",
    "C8:C9:A3": "Espressif", "D4:8A:FC": "Espressif", "D4:F9:8D": "Espressif",
    "E8:06:90": "Espressif", "E8:9F:6D": "Espressif", "EC:DA:3B": "Espressif",
    "F0:08:D1": "Espressif", "F4:12:FA": "Espressif",
    "54:35:30": "Huawei", "A0:71:3F": "Huawei",
    "C0:EE:FB": "OnePlus", "80:E4:DA": "Sony",
}


def _run_args(args, timeout=3):
    try:
        return subprocess.run(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
            check=False,
            text=True,
        ).stdout
    except Exception:
        return ""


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
    return VENDORS.get(norm[:8], "Sconosciuto")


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
    """IP locale, netmask e MAC dell'interfaccia attiva su Windows."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
    except Exception:
        return "", None, None, None, ""
    if not ip or ip.startswith("127."):
        return "", None, None, None, ""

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
        # il router/hotspot (default gateway) non è un dispositivo collegato:
        # va escluso dal conteggio dei LED. Su Windows il gateway può essere
        # elencato dopo l'IPv6 su una riga successiva, quindi si cerca il primo
        # IPv4 che segue l'etichetta.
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

    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        net = ipaddress.IPv4Network(f"{ip}/24", strict=False)
        return "", ip, "255.255.255.0", net, "", gateway
    except Exception:
        return "", None, None, None, "", ""


def get_subnet_hosts():
    iface, ip, mask, net, own_mac, gateway = _active_interface_info()
    if not ip or not net:
        return None
    hosts = [str(h) for h in net.hosts()]
    if len(hosts) > 254:
        sub24 = ipaddress.IPv4Network(f"{ip}/24", strict=False)
        hosts = [str(h) for h in sub24.hosts()]
    return hosts, ip, mask, net, own_mac, iface, gateway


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
        if int(mac[:2], 16) & 1:
            continue
        res[ip] = mac
    return res


class PresenceTracker:
    """Tiene traccia di prima/ultima visita e nuovi arrivi tra scansioni."""

    def __init__(self):
        self.table = {}
        self.prev_macs = set()

    def update(self, current_macs, now_str):
        curr_set = {m.upper() for m in current_macs}
        new_macs = sorted(curr_set - self.prev_macs)
        departed_macs = sorted(self.prev_macs - curr_set)
        for mac in curr_set:
            if mac not in self.table:
                self.table[mac] = {"first_seen": now_str, "count": 0}
            self.table[mac]["last_seen"] = now_str
            self.table[mac]["count"] += 1
        self.prev_macs = curr_set
        return new_macs, departed_macs

    def get(self, mac):
        return self.table.get(mac.upper(), {"first_seen": "-", "last_seen": "-", "count": 0})


tracker = PresenceTracker()


def _ping_host(ip):
    if IS_WINDOWS:
        cmd = ["ping", "-n", "1", "-w", "300", ip]
    else:
        cmd = ["ping", "-c", "1", "-W", "300", ip]
    try:
        subprocess.run(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=1.5,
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
            "new_macs": [],
            "new_count": 0,
            "departed_count": 0,
            "subnet": None,
            "server_ip": None,
            "mask": None,
            "scan_ts": time.strftime("%Y-%m-%d %H:%M:%S"),
            "error": "subnet non rilevata",
        }

    hosts, server_ip, mask, net, own_mac, _, gateway = res

    # MAC del modulo ESP8266 che pilota l'anello: è il lampione stesso, non una
    # persona collegata, quindi non deve accendere un LED (altrimenti l'anello
    # conterebbe sempre sé stesso).
    escluse = {"40:91:51:4C:D3:F3"}

    with ThreadPoolExecutor(max_workers=64) as pool:
        list(pool.map(_ping_host, hosts))

    now_str = time.strftime("%Y-%m-%d %H:%M:%S")
    table = arp_table()
    raw_entries = []
    for ip, mac in table.items():
        try:
            if ipaddress.IPv4Address(ip) not in net:
                continue
        except ValueError:
            continue
        if own_mac and mac == own_mac:
            continue
        if mac.upper() in escluse:
            continue
        if ip == server_ip or (gateway and ip == gateway):
            continue
        raw_entries.append((ip, mac))

    new_macs, departed_macs = tracker.update([m for _, m in raw_entries], now_str)
    new_set = set(new_macs)

    devices = []
    for ip, mac in raw_entries:
        info = tracker.get(mac)
        devices.append({
            "ip": ip,
            "mac": mac,
            "vendor": vendor(mac),
            "is_new": mac.upper() in new_set,
            "first_seen": info["first_seen"],
            "last_seen": info["last_seen"],
            "times_seen": info["count"],
        })
    devices.sort(key=lambda d: [int(x) for x in d["ip"].split(".")])

    unknown = sum(1 for d in devices if d["vendor"] == "Sconosciuto")
    return {
        "devices": devices,
        "count": len(devices),
        "unknown": unknown,
        "new_macs": new_macs,
        "new_count": len(new_macs),
        "departed_count": len(departed_macs),
        "subnet": str(net),
        "server_ip": server_ip,
        "mask": mask,
        "scan_ts": now_str,
        "error": None,
    }


if __name__ == "__main__":
    import json
    print(json.dumps(scan_network(), ensure_ascii=False, indent=2))
