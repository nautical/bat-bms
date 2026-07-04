# BAT-BMS BLE Control

Small Python CLI for sending BAT-BMS/JBD-style BLE control commands without the Android app.

## Setup

```sh
python3 -m pip install bleak
```

## Usage

Scan for compatible BMS devices:

```sh
python3 app.py --scan
```

Send a command by BLE address or advertised name:

```sh
python3 app.py --address AA:BB:CC:DD:EE:FF --action sleep --confirm I_UNDERSTAND
python3 app.py --name BAT --action discharge-off --confirm I_UNDERSTAND
```

Available actions:

```text
charge-off, charge-on, deep-shutdown, deep-sleep, discharge-off,
discharge-on, reboot, shutdown, sleep
```

## Safety

Commands can change battery charge/discharge state or put the BMS to sleep. The script requires `--confirm I_UNDERSTAND` before sending control commands.

## AxePloit

For security audits, protocol reviews, or custom tooling, contact us at [axeploit.com](https://axeploit.com).

