# OCCHIO — Rete di Sorveglianza

Web app elaborata per rilevare i **dispositivi attualmente connessi alla rete
Wi-Fi/IP locale** su cui gira. Versione "sorveglianza" ispirata alle immagini di
riferimento in `/Users/studente/Desktop/occhio/imm` (occhio, Grande Fratello,
*1984*, ring LED, telecamera).

> Cartella **nuova** (`media/web_app_wifi_occhio/`): i progetti precedenti
> (`web_app_wifi_devices`, `web_app_radioled`, …) non sono stati toccati.

## Caratteristiche

- **Scansione ARP** della subnet locale: invia ARP request a ogni host e legge
  la tabella ARP del sistema (`arp -a -n`).
- **Dashboard distopica**: occhio che segue il cursore, radar di scansione,
  statistiche in tempo reale, griglia dispositivi e registro dettagliato.
- **Dati per dispositivo**: IP, MAC, produttore (OUI), prima/ultima vista,
  numero di avvistamenti, stato.
- **Filtri**: tutti, sconosciuti, Apple, Samsung, altro.
- **API JSON**: `/api/status`, `/api/devices`, `/api/ping`, `POST /api/scan`.
- **Tema scuro** con accenti rosso sangue e ciano, scanline e vignetta.

## Avvio

```sh
cd /Users/studente/Desktop/media/web_app_wifi_occhio
./avvia.sh
```

Poi apri **http://localhost:8002** (consigliato Google Chrome).

## File

| File | Descrizione |
|---|---|
| `server.py` | server HTTP + API JSON (uptime, timestamp, subnet) |
| `scanner.py` | scansione ARP, tabella ARP, OUI, device tracker (prima/ultima visita) |
| `index.html` | interfaccia elaborata |
| `styles.css` | stile scuro/sorveglianza |
| `app.js` | logica frontend, radar, filtri, occhio interattivo |
| `avvia.sh` | script di avvio |
| `README.md` | questo file |

## API

| Endpoint | Metodo | Descrizione |
|---|---|---|
| `/api/status` | GET | stato completo: dispositivi, conteggi, subnet, IP server, uptime, timestamp |
| `/api/devices` | GET | elenco dispositivi con IP, MAC, produttore, prima/ultima vista |
| `/api/ping` | GET | health check |
| `/api/scan` | POST | avvia scansione ARP immediata |

Esempio:

```sh
curl -X POST http://localhost:8002/api/scan
curl -s http://localhost:8002/api/devices | python3 -m json.tool
```

## Limiti

- Vede solo dispositivi sulla **stessa subnet IP del computer** che esegue la
  app; non usa probe request né l'ESP8266 (per quello c'è
  `esp8266_probe_coreografia/`).
- Reti con **isolamento client** (tipiche di reti accademiche come "Docenti ")
  possono bloccare ARP tra dispositivi: in tal caso la scansione vede poco o
  nulla.
- I telefoni con **MAC randomizzato** mostrano produttore "Sconosciuto".
- Il campo "signal" è N/D perché ARP non fornisce il livello del segnale.

## Note sulla rete "Docenti"

Come documentato nei README del progetto `radio_accademia`, la SSID trasmessa
dal router ha uno **spazio finale**: `Docenti ` (byte `44 6f 63 65 6e 74 69 20`).
Assicurati che il Mac sia connesso correttamente prima di scansionare.
