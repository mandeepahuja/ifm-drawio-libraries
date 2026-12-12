"""Writes the list of parts that are NOT IO-Link devices ("nio") into catalog-index.json, from iolink-map.json (survey_iolink.py).

"nio" = sensors that are not IO-Link devices: the part's ifm.com page never mentions IO-Link. Quick Build never puts such a sensor on an
IO-Link master; it goes on a hub, or is left unplaced with a warning. An IO-Link sensor is never listed, because it works on a hub
(as a digital or analog input) and on a master, and the user chooses.

Only parts of the sensor libraries are listed (pressure, level, temperature, flow, vibration, position and motion, identification and
vision, display and signalling), and no E-parts (cables, brackets, adapters).

usage:  python update_iolink_index.py
"""
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SENSOR_LIBS = ("Pressure", "Level", "Temperature", "Flow", "Vibration", "Position", "Identification", "Display")


def main():
    idx_path = REPO / "catalog-index.json"
    idx = json.loads(idx_path.read_text(encoding="utf-8"))
    m = json.loads(Path(__file__).with_name("iolink-map.json").read_text(encoding="utf-8"))["p"]
    def sensor_part(s):
        lib = idx["libs"][idx["skus"][s][0]]
        return any(k in lib for k in SENSOR_LIBS) and not s.startswith("E")

    nio = sorted(s for s, v in m.items() if s in idx["skus"] and not s.endswith("X") and sensor_part(s) and v[0] == 0 and v[2] == 0)
    idx["nio"] = nio
    idx_path.write_text(json.dumps(idx, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(nio)} parts written to catalog-index.json as nio")


if __name__ == "__main__":
    main()
