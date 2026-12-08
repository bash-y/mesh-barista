# Mesh Barista (ENGR 4399 Project 2)

Three ESP32 nodes pour measured coffee/milk/cream (dyed water) over an ESP-NOW broadcast mesh.
Team: Sebastian "Bash" Cadena, Daniel Critchlow Jr. Not GRIM-01RE / GRIM-02RE (different project; never mention).

## Layout
- node1_pump_station/ pumps + 3 reservoir ultrasonic level sensors + buzzer
- node2_control_center/ joystick + OLED + buzzer (the user interface)
- node3_output/ cup ultrasonic level sensor + OLED + RGB status LED
- Each node folder: <node>.ino, barista_mesh.h, barista_web.h, barista_music.h, barista_sonar.h, dashboard_html.h. The barista_*.h headers and dashboard_html.h are copies, generated from dashboard_src/ (`python3 dashboard_src/build_assets.py`). Edit dashboard_src/, never the copies.
- harness/ host-side tests: `harness/run.sh` (firmware sim in C++ with Arduino stubs, then Playwright browser test of the dashboard). Both must pass before any push.
- docs/ wiring guide + presentation sources; WIRING.md wiring instructions.
- stl/mesh_barista_unibody_H2C.3mf: Keurig-style body, 8 parts on 7 plates for the Bambu H2C (330x320). Generators (make_unibody.py, make_3mf.py) are outside the repo in /home/claude/holder.

## Design rules
- ESP-NOW broadcast, own one-hop relay (seq dedupe, hop count), 250-byte frame limit (largest ~175 B). Callback signature differs for ESP32 core 2.x vs 3.x.
- Every node is a Wi-Fi AP, same SSID/password, 192.168.4.1, DNS wildcard so http://barista.io works. Endpoints /, /data, /cmd. Dashboard works from any node, so it survives Node 2 being off.
- States NORMAL / DEGRADED / SAFE. Boot in SAFE. Lock an ingredient <10% (immediately), unlock >20% held for 1 s (LEVEL_UNLOCK_MS, so one stray echo can't unlock). Cup full 90%. Cup data stale after 1.5 s, node LOST after 3 s. ACK needs Node 3 alive; Node 2 optional (gives DEGRADED).
- Pins: Node1 relays 25/26/27 (coffee/milk/cream), HC-SR04 Trig 18/19/23 Echo 32/33/34, buzzer 13. Node2 joystick X32 Y35 SW27, OLED 21/22, buzzer 25. Node3 HC-SR04 Trig 18 Echo 32, OLED 21/22 (mounted upside down: setRotation(2)), RGB 25/26/27 (common anode, LOW = on). Analog only on ADC1 (32-39).
- Level sensors are HC-SR04 ultrasonics (strip sensors dropped 2026-12-07), Vcc on VIN. Shared code in barista_sonar.h; % from two distances (EMPTY_MM, FULL_MM). Stray echoes: cup uses 2nd-shortest of 5 pings (errs full), reservoirs 2nd-longest (errs empty). No echo = cup 100 % / reservoir 0 %.
- Relays active-HIGH; avoid strapping pins 0/2/5/12/15. Joystick is calibrated at boot (resting value), thresholds are relative.
- MESH_SSID / MESH_PASSWORD are CHANGE_ME placeholders.

## Not yet verified on hardware
See HANDOFF.md for the current list. All four ultrasonics are wired and Nodes 1 and 3 run the ultrasonic firmware. Reservoirs use the cup's calibration (108 mm empty, 32 mm full: same cups and mounts), not measured in place. The milk sensor gets no echo (reads 0 %, pump locked): treated as out of order for the demo, so the system shows DEGRADED. Coffee/cream readings jump ~14 mm between pings. FLOW_ML_PER_S is still the default. harness/run.sh does not build: its stubs fell behind the firmware (pre-existing). Wokwi project is stale. Deck Results slide has placeholders.

## Workflow
Small diffs. Run harness/run.sh after any firmware or dashboard change. After editing dashboard_src/, rebuild assets and rerun. Commit with clear messages; don't push without being asked.
