#!/usr/bin/env python3
"""
Send BAT-BMS/JBD-style BLE control commands without the Android app.

Install dependency:
    python3 -m pip install bleak

Examples:
    python3 scripts/bms_ble_control.py --scan
    python3 scripts/bms_ble_control.py --address AA:BB:CC:DD:EE:FF --action sleep --confirm I_UNDERSTAND
    python3 scripts/bms_ble_control.py --name BAT --action discharge-off --confirm I_UNDERSTAND

"""

from __future__ import annotations

import argparse
import asyncio
import sys
from typing import Iterable

try:
    from bleak import BleakClient, BleakScanner
except ImportError:
    print("Missing dependency: bleak. Install it with: python3 -m pip install bleak", file=sys.stderr)
    raise SystemExit(2)


SERVICE_UUID = "0000ff00-0000-1000-8000-00805f9b34fb"
NOTIFY_UUID = "0000ff01-0000-1000-8000-00805f9b34fb"
WRITE_UUID = "0000ff02-0000-1000-8000-00805f9b34fb"


def checksum(cmd: int, payload: Iterable[int]) -> bytes:
    payload_bytes = bytes(payload)
    total = (cmd + len(payload_bytes) + sum(payload_bytes)) & 0xFFFF
    value = ((~total) + 1) & 0xFFFF
    return value.to_bytes(2, "big")


def build_frame(mode: int, cmd: int, payload: bytes) -> bytes:
    return bytes([0xDD, mode, cmd, len(payload)]) + payload + checksum(cmd, payload) + bytes([0x77])


COMMANDS = {
    "sleep": build_frame(0x5A, 0x0A, bytes([0x05, 0x00])),
    "shutdown": build_frame(0x5A, 0x0A, bytes([0x05, 0x00])),
    "deep-sleep": build_frame(0x5A, 0x0A, bytes([0x06, 0x00])),
    "deep-shutdown": build_frame(0x5A, 0x0A, bytes([0x06, 0x00])),
    "reboot": build_frame(0x5A, 0x0A, bytes([0x03, 0x00])),
    "charge-off": build_frame(0x5A, 0xFB, bytes([0x01, 0x01])),
    "charge-on": build_frame(0x5A, 0xFB, bytes([0x01, 0x00])),
    "discharge-off": build_frame(0x5A, 0xFB, bytes([0x00, 0x01])),
    "discharge-on": build_frame(0x5A, 0xFB, bytes([0x00, 0x00])),
}


def hex_spaced(data: bytes) -> str:
    return " ".join(f"{byte:02X}" for byte in data)


async def scan_devices(timeout: float) -> None:
    print(f"Scanning for {timeout:.1f}s...")
    devices = await BleakScanner.discover(timeout=timeout, service_uuids=[SERVICE_UUID])
    if not devices:
        print("No devices advertising the BAT-BMS service UUID were found.")
        return

    for device in devices:
        name = device.name or "(no name)"
        print(f"{device.address}  {name}")


async def resolve_device(address: str | None, name: str | None, timeout: float):
    if address:
        return address

    print(f"Scanning for device name containing {name!r}...")
    devices = await BleakScanner.discover(timeout=timeout, service_uuids=[SERVICE_UUID])
    for device in devices:
        if name and device.name and name.lower() in device.name.lower():
            print(f"Matched {device.address}  {device.name}")
            return device

    raise RuntimeError("Device not found. Try --scan, then pass --address from the scan output.")


async def send_command(args: argparse.Namespace) -> None:
    if args.confirm != "I_UNDERSTAND":
        raise RuntimeError("Refusing to send control command without: --confirm I_UNDERSTAND")

    frame = COMMANDS[args.action]
    target = await resolve_device(args.address, args.name, args.scan_timeout)
    responses: list[bytes] = []

    def on_notify(_: int, data: bytearray) -> None:
        response = bytes(data)
        responses.append(response)
        print(f"notify <- {hex_spaced(response)}")

    print(f"connect -> {target}")
    async with BleakClient(target, timeout=args.connect_timeout) as client:
        if not client.is_connected:
            raise RuntimeError("BLE connection failed")

        try:
            await client.start_notify(NOTIFY_UUID, on_notify)
            print(f"notify enabled on {NOTIFY_UUID}")
        except Exception as exc:
            print(f"warning: could not enable notify on {NOTIFY_UUID}: {exc}", file=sys.stderr)

        print(f"write  -> {hex_spaced(frame)}  ({args.action})")
        await client.write_gatt_char(WRITE_UUID, frame, response=True)
        await asyncio.sleep(args.wait_response)

        try:
            await client.stop_notify(NOTIFY_UUID)
        except Exception:
            pass

    if responses:
        print("done: command sent and notification response received")
    else:
        print("done: command sent; no notification response observed in wait window")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Control a BAT-BMS/JBD BLE battery using the app protocol.")
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--address", help="BLE address/identifier from --scan. On macOS this may be a UUID, not a MAC.")
    target.add_argument("--name", help="Scan and connect to the first device whose advertised name contains this text.")
    parser.add_argument("--scan", action="store_true", help="Scan and print devices advertising the BAT-BMS service UUID.")
    parser.add_argument("--scan-timeout", type=float, default=6.0, help="BLE scan timeout in seconds.")
    parser.add_argument("--connect-timeout", type=float, default=12.0, help="BLE connect timeout in seconds.")
    parser.add_argument("--wait-response", type=float, default=2.0, help="Seconds to wait for notify response after write.")
    parser.add_argument("--action", choices=sorted(COMMANDS), default="sleep", help="Control command to send.")
    parser.add_argument("--confirm", help="Required value: I_UNDERSTAND")
    return parser.parse_args()


async def main() -> None:
    args = parse_args()
    if args.scan:
        await scan_devices(args.scan_timeout)
        return
    if not args.address and not args.name:
        raise RuntimeError("Pass --scan, or provide --address/--name to send a command.")
    await send_command(args)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        raise SystemExit(130)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1)
