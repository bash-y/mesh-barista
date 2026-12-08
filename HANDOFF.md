# Mesh Barista: agent handoff

Status as of 2026-12-08 (late evening), for whoever picks this up next, human or agent.
Read `README.md` first for what the system is. This file is what is **not done yet**, how to work on the
hardware safely, and the traps we already hit.

The work itself is tracked as GitHub issues on the project board. Before creating or estimating an issue,
read `docs/AGILE.md`: it has the issue conventions the UIW-PMD dashboard reads (type, `Parent: #N`,
`Story points: N`, `Blocked by #N`) and the **story points guide** (1, 2, 3, 5, 8, 13 by how much is known,
dependencies and effort; 8 should be split, 13 must be).

## Current state in one paragraph

All four level sensors are now **HC-SR04 ultrasonic sensors** (the strip sensors drifted 50-100 counts and
were dropped on 2026-12-07). All four are wired, and **Nodes 1 and 3 run the ultrasonic firmware on
hardware**. Node 1's reservoirs use the cup's calibration (108 mm empty, 32 mm full), because they are the
same cups with the same sensor mounts. **The milk sensor gets no echo** (always 0 mm, so milk reads 0 % and
its pump is locked); the team decided to treat milk as **out of order for the demo**. Because a reservoir is
locked, the system shows DEGRADED instead of NORMAL (no buzzer: only SAFE alarms). Node 3's OLED is rotated
180 degrees (it is mounted upside down). Node 2 runs the unchanged repo firmware. All boards are flashed with the open demo network `Bashy` (`MESH_PASSWORD ""`);
the repo keeps the `CHANGE_ME` placeholders on purpose. The rest (mesh, dashboard on every node, order
queue, watchdog, pour music) is as before. Other gaps: **pump flow rates** (defaults), the **cream pump's
electrical noise**, **no hardware test of the order queue**, and **the test harness does not build**.

## Wrap-up plan for 2026-12-09 (do these first, in order)

Steps 1-3 were done on 2026-12-08 evening, except as noted.

1. ~~Wire the three reservoir ultrasonics to Node 1.~~ **Done.** Milk (Trig 19 / Echo 33) gets no echo:
   check those two wires, its VIN/GND, and that it points straight down, if anyone wants milk back. Trig GPIO 18 / 19 / 23, Echo GPIO 32 / 33 / 34
   (coffee / milk / cream), Vcc on **VIN** (5V), Gnd on GND. Remove the old strip-sensor wires from 32/33/34.
   Mount each sensor above its reservoir looking straight down, at least 2 cm above the fill line.
   Easy mistakes we already made on Node 3: Vcc on 3V3 (no echo at all), wires one pin over, and testing
   with the sensor facing up (no echo within the 1 m timeout reads as "no echo").
2. ~~Flash Node 1~~ **Done.** For next time: flash Node 1 with the new firmware (see "Flashing without committing credentials"). Before flashing,
   read the port's serial output to confirm it is Node 1 (`levels ...`): ports reshuffle on replug, and on
   2026-12-08 Node 2 got flashed with the wrong firmware that way (fixed).
3. **Calibrate the reservoirs: done with the cup's numbers, not measured in place.** `LEVEL_EMPTY_MM` /
   `LEVEL_FULL_MM` are 108 / 32 for all three (same cups and mounts as Node 3). Caveat: 0 % is now the
   cup bottom, not the pump's ~1 cm pickup level, so the 10 % lock (about 7.6 mm of liquid) trips a little
   *below* where the pump stops pulling. Measure in place if that matters (to-do 9). Original instructions: Serial prints `levels mm=a,b,c` once a second (also the
   dashboard Test tab, Inputs card). For each reservoir note the distance with the liquid at the level where
   the pump stops pulling (0 %) and at the fill line (100 %), put them in `LEVEL_EMPTY_MM` / `LEVEL_FULL_MM`
   in `node1_pump_station.ino` (currently placeholders 120 / 30 mm), and flash again.
4. **Pump flow rates** (`FLOW_ML_PER_S`, to-do 2 below) and the **order-queue dry run** (to-do 1).
5. **End-to-end cup stop:** pour with the joystick into the cup until Node 1 stops on "cup full (Node 3)".
   It should stop around 2.7 in of liquid (90 % of the 3 in full line).
6. **Commit** the calibration values (never the Wi-Fi name/password).

### What changed for the ultrasonics (2026-12-07/08)

- `dashboard_src/barista_sonar.h` (copied into every node folder by `build_assets.py`): ping, keep the last
  5 pings per sensor, pick one by rank, convert to mm (0.1715 mm per us) and to %.
- **Bench calibration** on a separate ideaspark test ESP32, same sensor and cup: the plain speed of sound
  matched a ruler within 0.05 in from 2.25 in to 3.4 in of water and still read 1.7 cm from the sensor.
  Resolution about 3 mm. So each sensor needs only two distances, no curve.
- **Stray echoes** come back late (and sometimes early). The cup uses the 2nd-shortest of 5 pings (errs
  "fuller": stops early, never overflows); reservoirs use the 2nd-longest (errs "emptier": locks early,
  never runs dry). **No echo** reads as cup 100 % (pour stops) and reservoir 0 % (pump locked).
- **Node 3 (cup):** Trig 18, Echo 32. Empty cup measured on Node 3 in the final position: **108 mm**.
  Full line set to **3 in of liquid** (`CUP_FULL_MM` 32) as a safety margin; stop at 90 % = about 2.7 in.
  Known quirk: the empty cup sometimes reads 98 mm (13 %), an early echo near the bottom. It errs safe.
- The serial lines are now `cup mm=` (Node 3) and `levels mm=` (Node 1); the dashboard's "raw" values
  are distances in mm.
- Docs updated: README, WIRING.md, CLAUDE.md. **Not updated: the wiring guide PDF** (`docs/build_wiring_pdf.py`
  still shows strip sensors) and the presentation.

### Reservoir readings are noisy (2026-12-08)

With the reservoirs empty, coffee alternated between 103 and 117 mm (one stray 77) and cream between 97
and 127 mm. Single bad readings briefly showed coffee at 40 % and unlocked its dry pump for 0.2 s. Fix:
a reservoir now unlocks only after reading above `LEVEL_UNLOCK_PCT` for `LEVEL_UNLOCK_MS` (1 s) straight;
locking is still immediate. Verified: no false unlocks in 20 s. The cause of the ~14 mm jumps (echoes off
the reservoir walls, or the three sensors hearing each other) is not investigated.

### The test harness does not build (pre-existing)

`harness/run.sh` fails to compile on `main` from before the ultrasonic work: its Arduino/ArduinoJson stubs
fell behind the firmware (missing `String::trim`/`substring`, `ledc*` for the buzzer music, `JsonArray::add`
of a `char*` for the order queue, and more, about 20 errors). A stub for `esp_task_wdt.h` and the ultrasonic
stubs/tests (`pulseIn`, `echoUs`, reservoir/cup distances) are already added. Remaining work: extend the
stubs until it builds, then fix any test expectations the order queue changed. `harness/pagetest.py` also
expects Linux (binds port 80 on 192.168.4.x) and the `sample_*.json` files the sim writes.

## To-do list, most important first

### Before the live demo

1. **Dry run the order queue on real hardware.** Never done. Join `Bashy` from 2-3 phones, open
   `http://barista.io`, place orders, pour them with joystick clicks (or `http://barista.io/#op`).
   Check: a latte pours coffee then milk with one continuous tune, the "ready" toast appears on the
   orderer's phone, Node 2/3 OLEDs show the name. Pump supply can stay off (relays still click).
2. **Measure each pump's flow rate.** `FLOW_ML_PER_S` in `node1_pump_station.ino` is still the default
   `20.0` for all three, so every timed pour is a guess. Run each pump 10 s into a measuring cup, mL / 10.
   Then measure the error on a 60 mL pour. Slide 6 currently shows the 20 mL/s default, labelled as an
   estimate: set `FLOW_ML_S` at the top of `docs/build_presentation.py` to the measured rate, reword the
   two hardware stats in `STATS` to say measured (adding the pour error), and rebuild (see "Building the docs").
3. **Fix the cream pump's electrical noise.** Starting the cream pump froze Node 1 twice (once with the
   relay closed). The watchdog now resets Node 1 into SAFE with all pumps off, so it is safe, but it
   will interrupt a demo. Fix: flyback diode across the cream pump (1N4007, stripe to +), pump supply
   ground tied to ESP32 GND with a short wire, 0.1 uF across the motor, wires away from the ESP32.
   Swap pumps to see if it follows the pump or the relay (GPIO 27). After a reset, Node 1's event log
   says why: "restarted by the watchdog" vs "restarted by a brownout".
4. **Fill the coffee and cream reservoirs.** A pump unlocks only above 20 %: with the cup calibration
   that is a distance under ~93 mm, about 1.5 cm of liquid, held for 1 s. Milk stays locked (out of order).
5. ~~Hide the Test and System tabs from the audience~~ **Done.** Without `#op` the page shows only the
   Order and Live tabs and no Acknowledge button (anyone can still press Stop pump). This only hides
   the controls: `/cmd` still accepts any command, so it is not security.
6. **Listen to the sounds once.** Written and flashed but never confirmed by ear: Node 2 boot chime,
   Node 2 jazz melody + Node 1 coffee-machine gurgle while pouring, "drink ready" phrase, and the
   2.7 kHz alarm (the old alarm was silent on passive buzzers). Tuning knobs are in
   `dashboard_src/barista_music.h` (`gurgleNow()`, `TUNE_*`). `POUR_SOUND` in Node 1 switches the
   gurgle to a walking bass line or off.

### Calibration (needs a ruler; "later" is fine, but the safety stops are rough until then)

7. ~~Measure the water sensors properly~~ / 8. ~~Stop the sensor drift~~ **Replaced:** the strip sensors
   are gone; see the wrap-up plan above for calibrating the ultrasonics.
9. **Check the dry-run lock height.** With the cup calibration the lock trips at about 7.6 mm of liquid,
   below the pump's ~1 cm pickup, so a pump can suck a little air before it locks. Either measure
   `LEVEL_EMPTY_MM` in place (distance with liquid at the pickup level) or raise `LEVEL_LOCK_PCT` /
   `LEVEL_UNLOCK_PCT` (e.g. 15 / 25).

### Docs

10. **Wiring guide PDF is out of date** (`docs/build_wiring_pdf.py`, then rebuild):
    - Still shows the strip water sensors. Copy the ultrasonic pin tables, mounting notes and power-up
      step 6 from `WIRING.md`.
    - Troubleshooting "Buzzer sounds all the time" assumes an active buzzer. The buzzers are passive and
      are driven with a tone now; replace with "No sound: check I/O on the right GPIO; a passive buzzer
      needs a tone, not HIGH/LOW".
    - It already shows VRx on GPIO 32.
11. **README hardware line** still says Node 1/2 "buzzer" without noting passive; fine, but mention it if
    you touch that section.

### Known code weaknesses (not urgent, worth knowing)

12. **Mesh duplicate filter is weak.** `barista_mesh.h` drops a message only if its `seq` equals the
    *last* seq seen from that node, so a relayed copy arriving after a newer message is processed twice
    (we saw doubled "pour refused: already pouring"). Orders (random key `k`) and `next` / `drop` (order
    id) are made safe against this. **`deaf` is not**: a doubled `deaf` toggles twice and does nothing.
    Proper fix: keep a small window of recent seqs per node instead of one.
13. **Web server can block a node up to 5 s** (Arduino `WebServer` waits on a slow phone). Node 1's
    watchdog is 3 s, so a phone with bad Wi-Fi could reset Node 1 into SAFE (logged as a watchdog
    restart). If that shows up, raise `WATCHDOG_MS` to ~6000 or move to an async web server.
14. **The order queue lives in Node 1's RAM.** A Node 1 reset (watchdog, unplug) empties it; people
    re-order. Max 7 orders and 10-character names, so the queue message fits one 250-byte ESP-NOW frame
    (worst case 225 bytes). The drink menu is defined twice and must match: `DRINK_NAME` / `DRINK_ML` in
    `dashboard_src/barista_web.h` and `DRINKS` in `dashboard_src/dashboard.html`.

## Presentation feedback (2026-11-12): where to take it next

Dr. Okan liked the project. These are his points from the class presentation, as directions for the
next version rather than demo fixes. Each one builds on the gaps above.

15. **Measurement accuracy is the main thing to develop.** Today a pour is a timed pump burst at an
    estimated rate (to-do 2) and the level sensors are rough backstops (to-dos 7-8), so we cannot yet
    say how many mL actually land in the cup. The next version needs a measured accuracy figure (for
    example, error on repeated 60 mL pours) and a way to improve it.
16. **Flow-rate ("CFM") control for different liquids.** Liquids such as milk, cream, syrups and
    alcohol have different viscosities, so one pump moves them at different rates. Look into
    calibrating flow per liquid, or measuring flow while pouring (a flow sensor) and closing the loop,
    instead of one fixed `FLOW_ML_PER_S` per pump. Note: CFM (cubic feet per minute) is a gas unit;
    for liquids we would report mL/s.
17. **Applications that need accurate doses:** bartending (exact pours per drink) and pharma, for
    example measuring antibiotics and similar doses. These raise the accuracy bar a lot, and pharma
    would also need traceability and materials that are safe for medicine. Keep them in mind when
    choosing what accuracy to aim for.
18. **Watertight, safe materials.** He was concerned about which materials touch the liquid and
    whether the build is watertight: tubing, fittings, containers and sensor mounting. The electronics
    sit next to open water today. Choose food-safe (and, for pharma, medical-grade) parts, seal the
    joints, and keep the electronics separate from the wet side.
19. **Pump and container selection.** Choose pumps and reservoirs for the job, not just what was on
    hand: how accurate and repeatable each pump type is at small volumes (for example, a peristaltic
    pump keeps the liquid inside the tube, which also helps with materials and cleaning), what liquids
    it can handle, and container material, shape and size.
20. **If we move to pressure-plate (weight) sensors, have an accuracy plan.** This is the "load cell
    under the cup" idea from the Lessons slide. Before committing, work out how to handle calibration
    with known weights, tare (an empty cup), drift with temperature and time, vibration while the
    pump runs, liquid density (weight to mL differs per liquid), and the resolution needed for small
    doses.
21. **Make it an accessory, not a replacement.** Position Mesh Barista as an add-on to the machines
    people already own, not a coffee machine that replaces them. That means designing adapters and
    couplings for things like Nespresso and Keurig machines, for example adding milk or cream to the
    cup a machine has just made.

## How to work on the hardware

**Board:** generic ESP32 Dev Module, FQBN `esp32:esp32:esp32` (core `esp32:esp32` 3.3.x).
Libraries: ArduinoJson 7, Adafruit SSD1306 + GFX (Nodes 2 and 3).

**Shared files:** never edit `barista_mesh.h`, `barista_web.h`, `barista_music.h`, `barista_sonar.h` or `dashboard_html.h`
inside a node folder. Edit the masters in `dashboard_src/` and run `python3 dashboard_src/build_assets.py`,
which copies them into all three sketch folders and regenerates the gzipped page.

**Flashing without committing credentials.** Copy the sketch to a scratch folder, set the Wi-Fi there,
compile and upload from the copy. The repo must keep `CHANGE_ME_SSID` / `CHANGE_ME_PASSWORD`.

```sh
S=/tmp/barista-build; n=node1_pump_station; port=/dev/cu.usbserial-4
mkdir -p "$S" && rm -rf "${S:?}/${n:?}" && cp -R "$n" "$S/"
sed -i '' 's/"CHANGE_ME_SSID"/"Bashy"/; s/"CHANGE_ME_PASSWORD"/""/' "$S/$n/$n.ino"
arduino-cli compile --fqbn esp32:esp32:esp32 "$S/$n"
arduino-cli upload --fqbn esp32:esp32:esp32 -p "$port" --upload-property upload.speed=115200 "$S/$n"
```

The default upload speed failed on Node 3's board on 2026-12-08; 115200 works on all of them (about 60 s).

Ports on the development Mac on 2026-12-08 (late): Node 1 `/dev/cu.usbserial-3`, Node 2 `/dev/cu.usbserial-4`,
Node 3 `/dev/cu.usbserial-0001`. **They change on replug.** Always confirm right before flashing by reading
the port: Node 1 prints `levels ...`, Node 2 the mesh dashboard / `EVENTS:`, Node 3 `cup mm=...`.

**Every flash or reset of Node 1 puts it in SAFE.** Click the joystick (or Acknowledge on the
dashboard) once to leave SAFE.

## Traps we already fell into

- **Opening a serial port resets the board on this Mac**, even with DTR/RTS set false. Reading Node 1
  or 3 can briefly drop them; reading Node 1 resets it into SAFE and **empties the order queue**.
- **The USB serial driver sometimes repeats the last line thousands of times** (looks like a board
  spamming one message at an impossible rate). It is the driver, not the firmware. When reading with
  pyserial, discard any `read()` that returns more than ~2000 bytes and keep reading.
- **A port can get stuck** (`termios.error: (22, 'Invalid argument')`). Unplug and replug the board.
- **GPIO 34 on Node 2's board reads ~0 V** even with nothing attached; that is why the joystick X
  moved to GPIO 32. Don't move it back.
- **Building the PDFs needs Python 3.12+ with Playwright**, and the system `python3` is 3.9. Make a venv:
  `/opt/homebrew/bin/python3.12 -m venv /tmp/pyvenv && /tmp/pyvenv/bin/pip install playwright qrcode`.
- **Wi-Fi password must be 0 or 8+ characters.** 1-7 characters and the access point never starts
  (ESP-NOW still works, the dashboard doesn't).

## Building the docs

```sh
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" /tmp/pyvenv/bin/python docs/build_wiring_pdf.py
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" /tmp/pyvenv/bin/python docs/build_presentation.py
```

The presentation loads its fonts from Google Fonts, so it needs internet. Its placeholders and the
QR code's Wi-Fi name are constants at the top of `docs/build_presentation.py`.

## Hardware facts worth keeping

- Cup: 4.5" (11.4 cm) tall. Ultrasonic in the lid: empty cup 108 mm, about 10.7 cm (4.2 in) from the
  sensor's cans to the inside bottom.
- HC-SR04: needs 5V (VIN) on these boards; reads down to 1.7 cm; 6 ms echo timeout (~1 m).
- Buzzers on Nodes 1 and 2 are **passive** (need a tone). Alarm tone `ALARM_HZ` = 2700.
- Pumps can't pull below ~1.0 cm of liquid in their reservoirs.
- Node 3's cup reading drives the cross-node stop; Node 1 needs a fresh cup reading (< 1.5 s) to pour.
