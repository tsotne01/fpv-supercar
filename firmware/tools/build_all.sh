#!/usr/bin/env bash
# Compile the car and every controller display mode for both supported MCUs.
# Requires arduino-cli with: arduino:avr, lgt8fx:avr cores and the libraries
# listed in firmware/README.md. Usage: bash firmware/tools/build_all.sh
set -euo pipefail

FIRMWARE="$(cd "$(dirname "$0")/.." && pwd)"
BUILD="${BUILD_DIR:-$FIRMWARE/../build/firmware}"
BOARDS=("arduino:avr:nano:cpu=atmega328" "lgt8fx:avr:328:clock_div=2")
MODES=(DISPLAY_OLED_SSD1306 DISPLAY_TFT_ST7735 DISPLAY_7SEG_5461AS DISPLAY_7SEG_3DIGIT DISPLAY_SERIAL DISPLAY_NONE)

"${PYTHON:-python3}" "$FIRMWARE/tools/sync_protocol.py" --check

for board in "${BOARDS[@]}"; do
  tag="${board//[:=]/_}"
  echo "== car | $board"
  arduino-cli compile -b "$board" --warnings all --build-path "$BUILD/car-$tag" "$FIRMWARE/car"
  for mode in "${MODES[@]}"; do
    echo "== controller | $board | $mode"
    arduino-cli compile -b "$board" --warnings all \
      --build-property "compiler.cpp.extra_flags=-DDISPLAY_MODE=$mode" \
      --build-path "$BUILD/controller-$tag-$mode" "$FIRMWARE/controller"
  done
done
echo "all firmware variants built"
