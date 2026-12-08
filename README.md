# Mesh Barista (ENGR 4399, Project 2)

A three-node ESP32 system that pours measured amounts of "coffee", "milk" and "cream" (dyed water).
It is the Project 2 smart water distribution system in a different costume: reservoirs are the source
tanks, the cup is the destination tank.

Team: Sebastian Cadena, Daniel Critchlow Jr

Final presentation: [docs/final/Mesh-Barista-Final-Presentation.pdf](docs/final/Mesh-Barista-Final-Presentation.pdf)
(11 slides; HTML in `docs/final/presentation.html`, speaker notes in [docs/final/speaker-notes.md](docs/final/speaker-notes.md)).
Earlier presentation: [docs/Mesh-Barista-Presentation.pdf](docs/Mesh-Barista-Presentation.pdf)

Simulated demo: [docs/demo/index.html](docs/demo/index.html). Download it and open it in a browser: the real dashboard
runs against a browser simulation of the three nodes (same rules as the firmware), with a guided ten-step fault tour.
Rebuild it after a dashboard change with `python3 docs/demo/build_demo.py`.

Open work, how to flash safely and known traps: [HANDOFF.md](HANDOFF.md)

## Nodes

| Node | Role | Hardware |
|---|---|---|
| 1 | Pump station (spec Node A) | 3 relays + pumps, 3 reservoir ultrasonic level sensors, buzzer |
| 2 | Control center and gateway (spec Node C) | joystick, OLED, buzzer, USB serial dashboard |
| 3 | Output (spec Node B) | cup ultrasonic level sensor, OLED, RGB status LED |

- Radio: ESP-NOW broadcast with a one-hop relay (`barista_mesh.h`). No router, no pairing.
- Messages: JSON with node, zone, seq, uptime, readings and state. Largest (a full order queue) is about 225 bytes (limit 250).
- Cross-node rule: Node 1 stops its pump when Node 3 reports the cup at 90 %.
- Fail-safe: Node 1 goes SAFE on its own (pumps off, buzzer on) when it loses Node 2 or Node 3.
  Leaving SAFE needs an operator acknowledge, and Node 3 must be back. Without Node 2 the system
  then runs DEGRADED from the web dashboard.

## Dashboard

Every node is a Wi-Fi access point with the same name and serves the same page.
Join the Wi-Fi (`MESH_SSID` / `MESH_PASSWORD`) and open **http://barista.io**. The name only works
while you are on that Wi-Fi: each node answers every DNS lookup with its own address, 192.168.4.1.
Type the `http://` part, and turn mobile data off on a phone so the lookup goes to the node.
Joining from the phone's Wi-Fi settings usually pops the page open by itself (the node redirects the
phone's internet check to the dashboard), but joining by scanning a Wi-Fi QR code does not, so slide 6
has a second QR code that opens http://barista.io. It keeps working when any one node is off. Node 2 also prints a text dashboard on USB serial (115200).

**Orders.** The dashboard opens on an Order tab: anyone on the Wi-Fi enters a name and picks a drink
(black coffee, latte, coffee & cream, glass of milk). Node 1 keeps the queue (up to 7) and pours a
drink's ingredients one after another. The operator starts each order: a joystick click pours the next
one (Node 2's OLED shows who is next), or open **http://barista.io/#op**: the operator view, with
Pour next and Remove, Acknowledge, and the Test and System tabs. Everyone else sees only Order and Live. The page tells each person when their drink is ready. Leave `MESH_PASSWORD` empty (`""`) for
an open network anyone in the room can join.

## Build

1. Arduino IDE with the ESP32 board package. Libraries: ArduinoJson; Adafruit SSD1306 and Adafruit GFX
   for Nodes 2 and 3.
2. Open each `nodeN_*/nodeN_*.ino` and set `MESH_SSID` and `MESH_PASSWORD` (8+ characters), the same
   on all three. The repo keeps placeholders on purpose: do not commit real values.
3. Flash one sketch per board.
4. Calibrate on the dashboard's Test tab: each ultrasonic sensor's distance in mm at 0 % and 100 % goes into
   `LEVEL_EMPTY_MM` / `LEVEL_FULL_MM` (Node 1) and `CUP_EMPTY_MM` / `CUP_FULL_MM` (Node 3); each pump's
   measured mL per second goes into `FLOW_ML_PER_S`.

**Calibration status (TODO):** the level sensors are HC-SR04 ultrasonics (the strip sensors drifted and were
dropped). On the bench the plain speed of sound matched a ruler within 0.05 in, so each sensor needs only its
distance at 0 % and 100 %. Node 3's cup is done (empty 108 mm, full = 3 in of liquid, stop at 90 %). Node 1's
reservoir values are **placeholders** until those sensors are mounted. `FLOW_ML_PER_S` is still the default
20 mL/s for every pump. Node 1 prints `levels mm=` and Node 3 `cup mm=` on serial once a second.

To change the page, edit `dashboard_src/dashboard.html` and run `python3 dashboard_src/build_assets.py`.
The script also copies the shared `barista_*.h` headers into each sketch folder.

## Wiring

Step-by-step wiring with connection diagrams, a power-up checklist and troubleshooting are in
[Mesh-Barista-Wiring-Guide.pdf](Mesh-Barista-Wiring-Guide.pdf) (text version: [WIRING.md](WIRING.md)). In short:

**Node 1:** relays IN on GPIO 25 / 26 / 27 (coffee / milk / cream), HC-SR04 Trig on GPIO 18 / 19 / 23 and Echo on
GPIO 32 / 33 / 34 (Vcc on VIN),
buzzer on GPIO 13. Pumps run from their own supply through each relay's COM and NO, with the supply
ground tied to ESP32 GND.

**Node 2:** joystick VRx GPIO 32, VRy GPIO 35, SW GPIO 27, powered from 3V3. OLED SDA 21 / SCL 22.
Buzzer GPIO 25.

**Node 3:** cup HC-SR04 Trig GPIO 18, Echo GPIO 32 (Vcc on VIN). OLED SDA 21 / SCL 22. RGB LED (common anode, V to 3V3)
R 25 / G 26 / B 27.
