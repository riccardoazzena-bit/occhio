# Anello LED WS2812 — collegamento con EROSIONE // OCCHIO

Ripristina il comportamento del progetto "radio LED": **un LED acceso per ogni
dispositivo collegato alla rete**. I dati arrivano dall'app tramite
`http://localhost:8005/api/status` (campo `count`).

## 1. Hardware

| Anello WS2812 | Arduino |
|---|---|
| DIN | **D6** (con resistenza da 330 Ω in serie) |
| 5V | 5V (meglio alimentatore esterno se accendi più di 8 LED) |
| GND | GND |

Se usi Arduino Nano/Uno e accendi tutti i 16 LED, la corrente può arrivare a
~1 A: in quel caso alimenta l'anello da un 5 V separato, tenendo i **GND in
comune**.

## 2. Firmware

1. Apri `erosione_occhio/firmware/led_anello/led_anello.ino` con l'IDE Arduino.
2. Installa la libreria **Adafruit NeoPixel** (Strumenti → Gestisci librerie).
3. Se il tuo anello ha 12 LED invece di 16, cambia `#define NUM_LEDS 12`.
   Se il cavo dati è su un altro pin, cambia `#define PIN_LED 6`.
4. Carica lo sketch sulla scheda.

Comportamento:

| Dispositivi | LED accesi | Colore |
|---|---|---|
| 0 | nessuno | spento |
| 1–4 | uno per dispositivo | ciano |
| 5–8 | uno per dispositivo | ambra |
| 9+ | uno per dispositivo (fino a 16, poi tutti) | rosso |

Le accensioni si dissolvono con una breve animazione; l'isteresi di 400 ms
evita sfarfallii quando un telefono entra ed esce dalla rete.

## 3. Ponte seriale

Chiudi il **monitor seriale** dell'IDE Arduino (la porta può essere aperta da
un solo programma) e collega la scheda. Poi:

```powershell
python erosione_occhio/led_bridge.py --list          # trova la porta COM
python erosione_occhio/led_bridge.py                 # usa la prima porta trovata
python erosione_occhio/led_bridge.py --port COM3     # oppure sceglila a mano
python erosione_occhio/led_bridge.py --dry-run       # prova senza scheda
```

Il ponte legge lo stato ogni 2 secondi e invia alla scheda righe come
`C:3` (conteggio dispositivi). Non serve pyserial: su Windows usa l'API
seriale di sistema; se pyserial è installato lo preferisce.

L'app `erosione_occhio` deve essere avviata (server su `localhost:8005`).

## 4. Se non vedi la porta COM

- il cavo USB è solo di ricarica → usa un cavo dati;
- manca il driver: per i cloni cinesi serve **CH340/CH341**, per gli originali
  FTDI o ATmega16U2;
- hai più porte: usa `--port COMx`.
