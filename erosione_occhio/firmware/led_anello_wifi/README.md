# Anello LED WS2812 in Wi-Fi (ESP8266) — EROSIONE // OCCHIO

Versione **senza cavo USB**: l'ESP8266 si collega alla stessa rete Wi-Fi del
computer, legge il conteggio dei dispositivi dall'app e accende un LED per
ognuno, con una piccola coreografia di luce.

```
ESP8266 + anello WS2812  --Wi-Fi-->  http://172.20.10.3:8005/api/status
```

## 1. Configurazione (in cima allo sketch)

Apri `led_anello_wifi.ino` e controlla queste costanti:

| Costante | Valore attuale | Note |
|---|---|---|
| `WIFI_SSID` | `"iPhone di Bianca "` | **attenzione allo spazio finale** nel nome dell'hotspot |
| `WIFI_PASS` | `"LA-TUA-PASSWORD"` | da inserire |
| `APP_HOST` | `"172.20.10.3"` | IP del PC sulla rete; si vede con `ipconfig` (voce Wi-Fi) |
| `APP_PORT` | `8005` | porta dell'app `erosione_occhio` |
| `PIN_LED` | `D4` | pin dati DIN dell'anello (sulle NodeMCU/Wemos di solito D4 o D2) |
| `NUM_LEDS` | `16` | metti `12` se l'anello ha 12 LED |
| `POLL_MS` | `2000` | ogni quanto interrogare l'app |

Per non scrivere la password nello sketch (che finisce su GitHub) copia
`secrets.h.example` in `secrets.h` nella stessa cartella e inserisci lì i
valori: `secrets.h` è ignorato da git e ha la precedenza sulle costanti sopra.

Se l'hotspot dell'iPhone cambia indirizzo al PC, non serve modificare
`APP_HOST`: lo sketch cerca automaticamente il computer nella subnet
dell'hotspot (`172.20.10.2` … `172.20.10.14`). In alternativa puoi impostare
un IP statico al PC nella subnet dell'hotspot (es. `172.20.10.3` /
`255.255.255.240`).

**Nota sicurezza iPhone**: se l'hotspot usa solo **WPA3**, l'ESP8266 (che
supporta WPA2) non riesce a collegarsi. Nelle impostazioni dell'hotspot su
iPhone attiva **Massima compatibilità** (usa 2,4 GHz / WPA2) oppure disattiva
WPA3.

## 2. Caricamento

Serve il cavo USB solo per caricare lo sketch (una volta):

1. Arduino IDE → Gestione schede → installa il core **esp8266** (se manca).
2. Seleziona la scheda: **NodeMCU 1.0 (ESP-12E Module)** oppure
   **LOLIN(WEMOS) D1 R2 & mini**.
3. Gestione librerie → installa **Adafruit NeoPixel**.
4. Collega la scheda, scegli la porta e premi Carica.
5. Dopo il caricamento puoi alimentarla con un qualsiasi alimentatore/cavo USB
   o power bank: non le serve più il computer.

Collegamenti dell'anello:

| Anello WS2812 | ESP8266 |
|---|---|
| DIN | `D4` (con resistenza da 330 Ω in serie, se ce l'hai) |
| 5V | `5V` / `VBUS` (alimentatore esterno per più di 8 LED) |
| GND | `GND` (GND in comune) |

## 3. Cosa fa

| Situazione | Anello |
|---|---|
| 0 dispositivi | tutti i 16 LED **bianchi** accesi |
| 1–16 dispositivi | un LED **rosso** per ogni dispositivo collegato: il gruppo di LED rossi **gira lungo l'anello** (un LED ogni 120 ms), tutti gli altri LED restano **bianchi** |
| Più di 16 dispositivi | tutti i 16 LED rossi |
| Nuova presenza | breve lampo di luce sul gruppo rosso |
| Wi-Fi assente | LED 0 blu pulsante, gli altri bianchi |
| Wi-Fi ok, app spenta | LED 0 ambra lampeggiante, gli altri bianchi |

I LED accesi hanno un'onda di luce che gira lungo l'anello; quando il numero
di dispositivi cambia l'aggiornamento è morbido (nessuno sfarfallio).

Il conteggio riguarda solo i **dispositivi client** collegati alla rete: il
router/hotspot (gateway predefinito) e il computer che esegue l'app sono
esclusi. Quando l'ESP8266 è collegato conta anche lui come un dispositivo.

## 4. Se l'ESP8266 non raggiunge l'app

- **Firewall di Windows**: la prima volta Windows può aver bloccato Python.
  Per aprire la porta 8005 in ingresso (PowerShell da amministratore):

  ```powershell
  netsh advfirewall firewall add rule name="EROSIONE 8005" dir=in action=allow protocol=TCP localport=8005
  ```

- Verifica dal telefono, collegato allo stesso hotspot, che
  `http://172.20.10.3:8005/api/status` si apra.
- Controlla che `WIFI_SSID` corrisponda esattamente al nome dell'hotspot
  (compreso lo spazio finale) e che la password sia giusta.
- Dal monitor seriale dell'IDE (115200 baud) vedi i messaggi di connessione,
  l'IP ottenuto dalla scheda ("Wi-Fi connesso, IP …"), "App trovata su …"
  quando la scheda scopre il computer, e "App non raggiungibile" se il PC non
  risponde.
