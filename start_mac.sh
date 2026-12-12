#!/bin/bash
set -e
cd "$(dirname "$0")"
swiftc wifi_rssi.swift -o wifi_rssi
mkdir -p WirelessLab.app/Contents/MacOS
swiftc ble_receiver.swift -o WirelessLab.app/Contents/MacOS/WirelessLab
cat > WirelessLab.app/Contents/Info.plist <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?><plist version="1.0"><dict><key>CFBundleIdentifier</key><string>org.wirelesslab.receiver</string><key>CFBundleExecutable</key><string>WirelessLab</string><key>CFBundleName</key><string>WirelessLab</string><key>CFBundlePackageType</key><string>APPL</string><key>NSBluetoothAlwaysUsageDescription</key><string>BLE performance experiment</string><key>NSBluetoothPeripheralUsageDescription</key><string>BLE performance experiment</string></dict></plist>
PLIST
codesign --force --sign - WirelessLab.app
./WirelessLab.app/Contents/MacOS/WirelessLab &
blepid=$!
trap 'kill "$blepid" 2>/dev/null || true' EXIT
python3 mac_wifi.py
