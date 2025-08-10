# Smart Irrigation Mower (Raspberry Pi)

Low-cost **robotic mower–assisted smart irrigation** for small-scale raspberry farms. This repository presents a cleaned, portfolio-ready package of my internship project, preserving original behavior while improving organization, logging, and documentation.

---

## Abstract
There is a need to develop affordable advanced technological solutions for the upliftment of small-scale farmers. Labor cost is one of the biggest challenges that small-scale farmers must face. To overcome the labor shortage and labor cost issue, we developed low-cost precision agricultural solutions for beginning raspberry farmers. The objective of this study was to develop an auto-mower-assisted smart irrigation system to assist with labor-demanding multiple farm operations of a small raspberry farm. This system includes (1) an automated robotic mower to mow the grass between the raspberry rows (2) a robotic soil moisture sampling system to measure soil moisture content from raspberry rows, and (3) an automated drip irrigation system. In this experiment, a robotic mower equipped with a soil moisture probe was tested in the raspberry research plot. Results and field data show that inexpensive robotic mowers can be used successfully for multiple tasks in small-scale farms. This robot successfully performed tasks of mowing the grass between rows, logged soil moisture content and geographic coordinates of sampling locations from raspberry rows, and assisted in automating the soil moisture-based irrigation actuator for a small-scale specialty crop farm.

---

## Credits & Provenance
This project was developed during my internship at **Central State University**. It integrates and refactors two legacy scripts:
- **Mower controller** with timing/race issues around movement commands and sampling.
- **Irrigation controller** for valve toggling.

**My contributions** (summarized):
- Integrated mower + irrigation flows into a **single, coherent control loop**.
- Implemented **3‑sample moisture averaging** and a **60s valve cooldown** for stability.
- Added **structured logging**, **.env configuration**, and **GPIO cleanup**.
- Hardened XML/serial parsing and preserved the **original CSV schema**.
- Wrote this **documentation** and packaged a professional repo.

Legacy snippets are credited inline where applicable. This repo is intended for academic/portfolio demonstration.

---

## Architecture (high level)

```
Robonect Mower (HTTP/XML)  <──>  Raspberry Pi (Python)
                                     │
                                     ├── SDI‑12 Moisture Sensor (USB Serial)
                                     ├── Linear Actuator (GPIO)
                                     ├── Irrigation Valves (HTTP endpoints)
                                     └── CSV Logging (./data), Text Logs (./logs)
```

**Control loop (simplified):**
1) Detect boundary wire → stop mower → deploy probe (actuator)
2) Read moisture 1–3x, compute rolling average
3) Decide **open/close valves** based on threshold + cooldown
4) Retract probe → reverse → resume mower → log to CSV

---

## Repository Structure

```
smart-irrigation-mower/
  README.md
  CHANGELOG.md
  LICENSE
  requirements.txt
  .gitignore
  .env.example
  src/
    main.py            # Full working script (as used in field)
  data/                # CSV output (gitignored)
  logs/                # Log output (gitignored)
```

---

## Setup

### 1) Hardware
- Raspberry Pi (GPIO enabled)
- SDI‑12 moisture sensor (via USB serial adapter)
- Linear actuator + limit/stop switch
- Robonect-enabled mower reachable over local network
- HTTP-controllable irrigation valves (ESP/Tasmota/relay system)

### 2) Software
```bash
sudo apt-get update && sudo apt-get install -y python3-pip
pip3 install -r requirements.txt
```

> **Note**: `RPi.GPIO` installs only on Raspberry Pi. For local development you can comment it out.

### 3) Environment Variables
Copy and edit:
```bash
cp .env.example .env
# Open .env and set your IPs, credentials, and pins
```
> Keep your real `.env` **private**. Only commit `.env.example`.

### 4) Run
```bash
python3 src/main.py
```

CSV files will appear under `./data/` with a header matching the original schema.
Logs will be written to `./logs/log.txt` (configurable).

---

## Configuration & Safety Notes
- **Pins** use **BOARD** numbering; verify physical mapping.
- If **serial** fails, script continues and logs failures; moisture cells may be blank.
- If **mower endpoints** fail, commands are skipped and warnings logged.
- **Never** commit real passwords or internal IPs. Use the provided `.env.example` pattern.

---

## Portfolio Highlights
- Full-stack embedded system: **HTTP + GPIO + Serial + CSV**.
- Field-validated automation: **averaging + cooldown** reduces false triggers.
- Clear, reproducible repo for reviewers: **README, CHANGELOG, LICENSE**.

---

## License
**MIT License** for my contributions. Legacy portions remain subject to their original terms, if known. Published with permission from **Central State University** for academic demonstration and portfolio purposes.
