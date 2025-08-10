# Demo Guide (Mock Mode)

Run this project without hardware on Windows/macOS/Linux.

## Install
```bash
pip install -r requirements.txt
```

## Enable Mock Mode
```bash
cp .env.example .env  # if you don't already have one
# then open .env and set:
# MOCK=1
```

## Run
```bash
python src/main.py
```

- Logs: `./logs/log.txt`
- CSV:  `./data/*.csv`
- Auto-exits after ~6 loops.

## On Raspberry Pi (real hardware)
- Leave `MOCK=0` in `.env`
- Make sure `RPi.GPIO` installs (it will from `requirements.txt` on Linux)
- Run with sudo if needed:
```bash
sudo python3 src/main.py
```
