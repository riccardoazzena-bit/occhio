# Erosion Research Project

This repository contains the code and resources for an erosion research project, specifically focused on eye-related erosion phenomena. The project includes various components for data collection, analysis, and visualization.

## Project Structure

- **erosione_occhio/** - Main application directory with core functionality
  - `app.js` - Main application logic
  - `index.html` - Web interface
  - `audio.js` - Audio processing components
  - `convert_stl.py` - STL file conversion scripts
  - `led_bridge.py` - Serial bridge to the WS2812 LED ring (device count)
  - `firmware/led_anello/` - Arduino firmware for the LED ring (USB serial)
  - `firmware/led_anello_wifi/` - ESP8266 Wi-Fi firmware with light choreography
  - `firmware/test_anello/` - test sketch that lights all ring LEDs (white)
  - `modello_3d/` - 3D modeling components
    - `prepara_ratto.py` - Prepares the scanned *Ratto di Proserpina* STL files
    - `genera_proserpina_busto.py` - Fallback procedural bust generator
    - `genera_proserpina.py` - Proserpina generation script
    - `genera_scultura.py` - Sculpture generation script

- **immagini_scultura/** - Sculpture image processing and analysis
- **radio_accademia/** - Radio academic research components
- **web_app_wifi_occhio/** - WiFi monitoring web application

## Features

This project includes:
- Web-based interface for erosion analysis
- 3D modeling capabilities for erosion visualization
- Audio processing for sound-related erosion data
- Image processing for sculptural analysis
- WiFi monitoring functionality
- LED ring (WS2812) driven by the number of connected devices

## LED ring

The Arduino sketch in `erosione_occhio/firmware/led_anello/` lights one LED of
the ring for each device found on the Wi-Fi network (cyan up to 4, amber up to
8, red above). The bridge reads `/api/status` from the web app and sends the
count over USB serial:

```sh
python erosione_occhio/led_bridge.py --list    # find the COM port
python erosione_occhio/led_bridge.py          # start the bridge
```

See `erosione_occhio/firmware/led_anello/README.md` for wiring and details.

### Wi-Fi version (ESP8266, no USB cable)

`erosione_occhio/firmware/led_anello_wifi/led_anello_wifi.ino` connects to the
same Wi-Fi network as the computer, polls `http://<PC-IP>:8005/api/status` every
2 seconds and lights a **rotating group of red LEDs** (one per connected device)
while all the other LEDs stay **white**, with a light wave on the red LEDs and
a flash on new arrivals. Configure SSID, password, PC IP, LED pin and ring size at the
top of the sketch; see `erosione_occhio/firmware/led_anello_wifi/README.md`.

The count includes only the client devices on the network: the router/hotspot
(default gateway), the computer running the app and the ESP8266 board driving
the ring are excluded, so the ring lights one LED per other connected device.

## Getting Started

1. Navigate to the main directory: `cd erosione_occhio`
2. Install dependencies as needed
3. Run the application using the provided scripts

## Requirements

- Node.js (for web components)
- Python (for data processing and 3D modeling)
- Browser for web interface

## Contributing

This project is part of academic research in erosion phenomena, particularly focusing on eye-related erosion patterns.

## License

This project is part of an academic research work. Please contact the author for usage permissions.