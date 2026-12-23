# 🖥️ CoreDeck v3.0

![Platform](https://shields.io)
![Hardware](https://shields.io)
![Python](https://shields.io)
![License](https://shields.io)

> **Real-time PC hardware telemetry & wireless Stream Deck controller for Windows and Linux.**  
> *Monitoramento de hardware em tempo real e controle remoto sem fio estilo Stream Deck para Windows e Linux.*

---

## 📖 About / Sobre o Projeto

**CoreDeck** transforms your smartphone into a low-latency wireless telemetry dashboard and remote control deck for your PC. Born on a workbench out of a \$8 ESP32, an OLED display, and a recycled perfume box, it evolved into a full cross-platform ecosystem available in two editions:

O **CoreDeck** transforma seu celular em um painel de telemetria de baixa latência e controle remoto sem fio para o seu PC. Nascido na bancada com um ESP32, um display OLED e uma caixa de perfume reciclada, o projeto evoluiu para um ecossistema multiplataforma dividido em duas edições:

*   **CoreDeck Definitive (ESP32 + OLED):** Dedicated physical desk monitor displaying real-time FPS, CPU/GPU temps, and VRAM/RAM usage, with built-in Wi-Fi Manager (NVS Flash storage) and web server.
*   **CoreDeck Lite (Software Only):** Zero extra hardware required! Runs an embedded Python web server directly on your PC so you can control everything from your phone over local Wi-Fi.

---

## ✨ Features / Funcionalidades

*   📊 **Real-Time Telemetry:** FPS (via RTSS on Windows), CPU/GPU usage & temperatures, and dynamic VRAM / Shared iGPU RAM detection.
*   🎮 **Steam Auto-Sync:** Automatically scans `libraryfolders.vdf` and `.acf` manifests across all drives (Windows & Linux) to generate one-tap game launch buttons.
*   🔊 **System Audio Control:** Real-time volume slider and instant mute toggle (`pycaw` on Windows / `wpctl` PipeWire on Linux).
*   ⌨️ **Remote Keyboard & Shortcuts:** Send text from your phone (preserving your PC clipboard) plus quick macro keys (`Enter`, `Space`, `Esc`, `Alt+Tab`).
*   ⚡ **Session Management:** Launch Steam Big Picture, force-close frozen Steam games, or shut down the PC remotely.
*   📡 **Plug & Play Wi-Fi Manager (Definitive):** First-boot `CoreDeck-Setup` Access Point to scan and save your Wi-Fi/Hotspot credentials permanently in Flash memory (hold `BOOT` for 4s to reset).

---

## 📂 Repository Structure / Estrutura de Pastas

```text
CoreDeck/
├── definitive/               # ESP32 + OLED Edition
│   ├── CoreDeck_ESP32.ino    # ESP32 Firmware with NVS Wi-Fi Manager
│   └── Core.pyw              # Cross-platform PC Serial Agent (silent background on Windows)
├── lite/                     # Software-Only Edition (No ESP32 needed)
│   └── core_lite.pyw         # Standalone Python Web Server + Agent
├── requirements.txt          # Python dependencies
└── README.md
```

---

## 🔌 Hardware Wiring (Definitive Edition) / Esquema de Ligação

Connect the **0.96" I2C OLED Display (SSD1306)** to your **ESP32** using 4 jumper wires:

| OLED Pin | ESP32 Pin | Function |
| :--- | :--- | :--- |
| **VCC** | `3.3V` | Power / Alimentação |
| **GND** | `GND` | Ground / Terra |
| **SDA** | `GPIO 21` | I2C Data |
| **SCL** | `GPIO 22` | I2C Clock |

---

## 🚀 Quick Start / Como Instalar

### 1. Install Python Dependencies / Instalar Dependências
```bash
pip install -r requirements.txt
```
*(On Windows, run [LibreHardwareMonitor](https://github.com) with its Remote Web Server enabled on port `8085` for full temperature sensors, and [RTSS](https://guru3d.com) for FPS).*

### 2. Running CoreDeck Lite (No ESP32)
```bash
python lite/core_lite.pyw
```
Open the local IP address displayed in the terminal (e.g., `http://192.168.X.X:8899`) on your smartphone browser. *(Tip: On Windows, double-clicking `.pyw` runs it silently in the background).*

### 3. Running CoreDeck Definitive (ESP32 + OLED)
1. Flash `definitive/CoreDeck_ESP32.ino` to your ESP32 using the Arduino IDE (requires `Adafruit GFX` and `Adafruit SSD1306` libraries).
2. Connect your phone to the **`CoreDeck-Setup`** Wi-Fi (`12345678`), open `http://192.168.4.1`, scan for your PC Hotspot/Router, and save.
3. Run the PC agent (auto-detects COM/ttyUSB port):
```bash
python definitive/Core.pyw
```
4. Access **`http://coredeck.local`** on your smartphone!

---

## Testes / tests
funcionou em um notebook com Celeron 6305, usando apenas 3% de uso da CPU, em meu Pc principal (5700x) não usou praticamente nada de CPU


## 👨‍💻 Author / Autor

Developed by **@CoreTesterTry**  
*"Everything started with R$ 40, a perfume box, and a dream."*

---

## 📄 Créditos e Licenças * **

This project is licensed under the **MIT License** - see the [LICENSE](LICENSE) file for details.

LibreHardwareMonitorLib** — Utilizado para leitura nativa de sensores no Windows sob licença [MPL-2.0](https://mozilla.org).
