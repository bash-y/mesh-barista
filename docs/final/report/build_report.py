"""Builds the Mesh Barista final report (Project 2, ENGR 4399) as docs/final/Mesh-Barista-Final-Report.docx.
It updates the 11/12 Project 2 report to the system as built on 12/08: ultrasonic level sensors, the 1 s unlock
hold, the printed enclosure, the order queue, the instructor's feedback, and the honest status of each check.
Run from the repo root (needs python-docx; figures: python docs/final/report/figures/make_figures.py):
    python docs/final/report/build_report.py
template.docx carries the course template's page setup, title block and metadata table.
"""
import copy, re, sys
from pathlib import Path
import docx
from docx.shared import Pt, Inches, RGBColor, Emu
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
FIG = HERE / "figures"
VER = HERE / "verification"
NAVY = RGBColor(0x1F, 0x38, 0x64)

d = docx.Document(HERE / "template.docx")
body = d.element.body
# keep the 4 title paragraphs and the metadata table; drop everything else except the section properties
for el in list(body)[5:]:
    if el.tag != qn("w:sectPr"):
        body.remove(el)
SECT = body[-1]


def _insert(el):
    SECT.addprevious(el)
    return el


def para(text="", size=11, bold=False, italic=False, align="justify", after=8, before=0, font="Calibri",
         color=None, indent=None, keep=False):
    p = d.add_paragraph()
    _insert(p._p)
    pf = p.paragraph_format
    pf.space_after = Pt(after)
    pf.space_before = Pt(before)
    if keep:
        pf.keep_with_next = True
    if indent is not None:
        pf.left_indent = Inches(indent)
    p.alignment = {"justify": WD_ALIGN_PARAGRAPH.JUSTIFY, "center": WD_ALIGN_PARAGRAPH.CENTER,
                   "left": WD_ALIGN_PARAGRAPH.LEFT}[align]
    if text:
        rich(p, text, size, bold, italic, font, color)
    return p


def rich(p, text, size=11, bold=False, italic=False, font="Calibri", color=None):
    """**bold** and *italic* and `code` spans inside text."""
    for part in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)", text):
        if not part:
            continue
        b, i, f = bold, italic, font
        if part.startswith("**"):
            part, b = part[2:-2], True
        elif part.startswith("`"):
            part, f = part[1:-1], "Consolas"
        elif part.startswith("*"):
            part, i = part[1:-1], True
        r = p.add_run(part)
        r.font.name = f
        r._r.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), f)
        r.font.size = Pt(size - (1 if f == "Consolas" and size > 9 else 0))
        r.bold, r.italic = b, i
        if color:
            r.font.color.rgb = color
    return p


def heading(text, level):
    p = para(text, size=14 if level == 1 else 12, bold=True, align="left", color=NAVY,
             after=6.5 if level == 1 else 5, before=13 if level == 1 else 10, keep=True)
    pPr = p._p.get_or_add_pPr()
    st = OxmlElement("w:pStyle"); st.set(qn("w:val"), f"Heading{level}"); pPr.insert(0, st)
    ol = OxmlElement("w:outlineLvl"); ol.set(qn("w:val"), str(level - 1)); pPr.append(ol)
    p.paragraph_format.keep_together = True
    return p


def sub(text):
    return para(text, bold=True, align="left", after=2, before=6, keep=True)


def bullets(items, bold_lead=True):
    for it in items:
        p = para("", align="justify", after=3, indent=0.25)
        p.paragraph_format.first_line_indent = Inches(-0.18)
        rich(p, "•  ")
        if bold_lead and ". " in it and not it.startswith("`"):
            lead, rest = it.split(". ", 1)
            rich(p, lead + ". ", bold=True)
            rich(p, rest)
        else:
            rich(p, it)


fig_n, tab_n = [0], [0]


def figure(path, caption, width=6.3):
    fig_n[0] += 1
    p = para(align="center", after=2, keep=True)
    p.add_run().add_picture(str(path), width=Inches(width))
    para(f"Figure {fig_n[0]}. {caption}", size=9.5, italic=True, align="center", after=10)
    return fig_n[0]


def code(lines, size=7.5):
    for ln in lines:
        p = para("", align="left", after=0, indent=0.06)
        p.paragraph_format.line_spacing = 1.0
        r = p.add_run(ln.rstrip("\n").replace("\t", "    ") or " ")
        r.font.name = "Consolas"
        r._r.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "Consolas")
        r.font.size = Pt(size)
        shd = OxmlElement("w:shd"); shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), "F4F4F4")
        p._p.get_or_add_pPr().append(shd)
    para("", after=4)


def _cell_fmt(cell, width, fill=None):
    tcPr = cell._tc.get_or_add_tcPr()
    w = OxmlElement("w:tcW"); w.set(qn("w:type"), "dxa"); w.set(qn("w:w"), str(width)); tcPr.append(w)
    if fill:
        s = OxmlElement("w:shd"); s.set(qn("w:val"), "clear"); s.set(qn("w:color"), "auto"); s.set(qn("w:fill"), fill); tcPr.append(s)
    mar = OxmlElement("w:tcMar")
    for side, v in (("top", 40), ("left", 80), ("bottom", 40), ("right", 80)):
        m = OxmlElement(f"w:{side}"); m.set(qn("w:type"), "dxa"); m.set(qn("w:w"), str(v)); mar.append(m)
    tcPr.append(mar)
    va = OxmlElement("w:vAlign"); va.set(qn("w:val"), "center"); tcPr.append(va)


def table(caption, header, rows, widths, size=9):
    tab_n[0] += 1
    para(f"Table {tab_n[0]}. {caption}", size=10.5, bold=True, align="left", after=3, keep=True)
    total = 9360
    tw = [int(total * w / sum(widths)) for w in widths]
    t = d.add_table(rows=1 + len(rows), cols=len(header))
    _insert(t._tbl)
    tblPr = t._tbl.tblPr
    for tag, val in (("w:jc", "center"),):
        e = OxmlElement(tag); e.set(qn("w:val"), val); tblPr.append(e)
    b = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{side}"); e.set(qn("w:val"), "single"); e.set(qn("w:color"), "AAAAAA"); e.set(qn("w:sz"), "4"); b.append(e)
    tblPr.append(b)
    lay = OxmlElement("w:tblLayout"); lay.set(qn("w:type"), "fixed"); tblPr.append(lay)
    for i, row in enumerate([header] + rows):
        tr = t.rows[i]._tr
        trPr = tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
        if i == 0:
            trPr.append(OxmlElement("w:tblHeader"))
        for j, txt in enumerate(row):
            c = t.rows[i].cells[j]
            _cell_fmt(c, tw[j], "1F3864" if i == 0 else ("F2F5FA" if i % 2 == 0 else None))
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.space_before = Pt(1)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i == 0 else WD_ALIGN_PARAGRAPH.LEFT
            if i == 0:
                rich(p, txt, size=size + 0.5, bold=True, color=RGBColor(255, 255, 255))
            else:
                rich(p, txt, size=size)
    para("", after=4)
    return tab_n[0]


def _footer_run(p, text=None, field=None):
    """A grey 8 pt Calibri run: plain text, or a field (PAGE, NUMPAGES) that Word fills in."""
    def run():
        r = p.add_run()
        r.font.name = "Calibri"; r.font.size = Pt(8); r.font.color.rgb = RGBColor(0x88, 0x88, 0x88)
        return r
    if text is not None:
        run().text = text
        return
    for kind, instr in (("begin", None), (None, f" {field} "), ("separate", None), (None, "1"), ("end", None)):
        r = run()
        if kind:
            fc = OxmlElement("w:fldChar"); fc.set(qn("w:fldCharType"), kind); r._r.append(fc)
        elif instr.strip() == field:
            it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = instr; r._r.append(it)
        else:
            r.text = instr  # placeholder shown until Word updates the field


for sec in d.sections:
    ft = sec.footer
    for p in ft.paragraphs[1:]:
        p._p.getparent().remove(p._p)
    p = ft.paragraphs[0]
    for r in list(p.runs):
        r._r.getparent().remove(r._r)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _footer_run(p, "Project 2 — Mesh Barista (Final Report)  •  Critchlow & Cadena  •  Page ")
    _footer_run(p, field="PAGE")
    _footer_run(p, " of ")
    _footer_run(p, field="NUMPAGES")

COMMIT = "c109f41"

# ====================================================================================== title block
title = d.paragraphs
title[1].runs[0].text = "Project 2 Final Report"
for r in title[1].runs[1:]: r.text = ""
title[2].runs[0].text = "Mesh Barista: A Distributed, Resilient Smart Water Distribution and Pump Control System"
for r in title[2].runs[1:]: r.text = ""
title[3].runs[0].text = "Daniel Critchlow Jr. & Sebastian Cadena  •  Fall 2026  •  Final version 12/08/2026"
for r in title[3].runs[1:]: r.text = ""

META = [
    ("Course", "ENGR 4399 ST: Cyber-Physical and IoT Systems"),
    ("Instructor", "Dr. Okan Caglayan"),
    ("Semester / Term", "Fall 2026"),
    ("Assignment # / Title", "Project 2 — Smart Water Distribution and Pump Control: A Distributed, Resilient "
                             "Cyber-Physical System (Report & Presentation). Team build: “Mesh Barista”"),
    ("Dates", "First report and presentation 11/12/2026; final presentation and this final report 12/08/2026"),
    ("Student Name(s)", "Critchlow, Daniel Jr.; Cadena, Sebastian"),
    ("Group Members", "Critchlow, Daniel Jr.; Cadena, Sebastian"),
    ("Wokwi Project URL", "No public share link saved. The Wokwi project (Node 1 firmware with emulated Node 2 and "
                          "Node 3 peers, 11/12 build) is described in Section 5. Source: github.com/bash-y/mesh-barista "
                          f"(commit {COMMIT})"),
    ("Microcontroller Board / Model", "3 × Espressif ESP32 DevKit (generic ESP32 Dev Module, FQBN esp32:esp32:esp32); "
                                      "Wokwi part board-esp32-devkit-c-v4"),
    ("Components Used", "Node 1: 3 HC-SR04 ultrasonic level sensors, 3 active-HIGH relay modules (NO contact), 3 "
                        "submersible pumps on their own supply with 1N4007 flyback diodes, 10 kΩ pull-downs, passive "
                        "buzzer. Node 2: analog joystick, SSD1306 128×64 I²C OLED, passive buzzer. Node 3: HC-SR04 "
                        "ultrasonic in the cup lid, SSD1306 OLED, common-anode RGB LED. Enclosure: 3D-printed "
                        "Keurig-style body (8 parts, Bambu H2C)"),
    ("Network", "ESP-NOW broadcast on channel 1 with a one-hop relay (no router, no cloud); every node is also a "
                "Wi-Fi access point serving the web dashboard"),
    ("Firmware Framework", "Arduino core for ESP32 3.3.12; libraries: ArduinoJson 7, Adafruit SSD1306 / GFX; "
                           "ESP-NOW, WebServer, DNSServer and the task watchdog from the board package"),
]
mt = d.tables[0]
while len(mt.rows) > len(META):
    mt._tbl.remove(mt.rows[-1]._tr)
for i, (k, v) in enumerate(META):
    for j, txt in enumerate((k, v)):
        c = mt.rows[i].cells[j]
        p = c.paragraphs[0]
        for r in p.runs[1:]:
            r._r.getparent().remove(r._r)
        p.runs[0].text = txt
        for extra in c.paragraphs[1:]:
            extra._p.getparent().remove(extra._p)

# ====================================================================================== abstract
heading("Abstract", 1)
para("Project 1 trusted one ESP32 and a cloud API with every decision; this project removes that single point of "
     "failure. Mesh Barista pours measured amounts of three liquids (dyed water standing in for coffee, milk and "
     "cream) from three source reservoirs into a cup, which is the brief's water-distribution system at bench "
     "scale. Three ESP32 nodes divide the work: Node 1 owns the reservoir level sensors and three relay-driven "
     "pumps, Node 2 is the operator console and gateway (joystick, OLED, buzzer, USB serial dashboard), and Node 3 "
     "measures the cup. The nodes exchange JSON heartbeats over ESP-NOW broadcast, with a one-hop relay that "
     "forwards traffic between nodes that are out of each other's range, and every node serves the same web "
     "dashboard from its own access point. The cross-node control rule is that Node 1 stops its pump when Node 3 "
     "reports the cup at 90 %, and never pours on a cup reading older than 1.5 s. A three-state machine (NORMAL, "
     "DEGRADED, SAFE) on Node 1 adds a dry-run lock with 10 %/20 % hysteresis. Node 1 also enters SAFE on its own "
     "(all pumps off, alarm, zone named) within 3 s of losing either peer, and leaves SAFE only on an operator "
     "acknowledgement once the cup node is back.")
para("This final report updates the 11/12 report to the system as built in December. The resistive strip level "
     "sensors drifted 50–100 ADC counts at a constant level and were replaced on 12/07 by HC-SR04 ultrasonic "
     "sensors, which matched a ruler within 0.05 in on the bench. Each sensor takes five pings and keeps one by "
     "rank, chosen so that a stray echo always errs toward stopping. A reservoir now unlocks only after reading "
     "above 20 % for a full second, a fix for a measured false unlock. The electronics sit in a 3D-printed, "
     "Keurig-style enclosure. All three sketches compile at the final commit, and the logic was verified in an "
     "18-scenario three-node simulation and an 11-case Wokwi project (both on the 11/12 build) and in the class "
     "demonstration. Two gaps remain open and are stated plainly: the pump flow rates are still an estimate, so "
     "there is no pour-accuracy figure yet, and the milk reservoir's sensor gets no echo, so milk is out of order "
     "and the system runs DEGRADED.")

heading("Design Description and Analysis", 1)

# ====================================================================================== 1
heading("1. Problem Interpretation and System Overview", 2)
para("The brief describes a water network spread over several zones: a source tank with a pump, a distribution "
     "zone with a destination tank, and an operator who needs to know what is happening. The failures it names "
     "all share one cause: a controller that keeps acting after it has lost the information it depends on. A pump "
     "that cannot hear the destination tank keeps filling it until it overflows; a pump that does not watch its "
     "own source runs dry and burns out; and a central controller or router that fails silently takes every zone "
     "with it, leaving the operator unable to tell which part failed. The engineering problem is therefore "
     "less about moving water than about **what each node does when information stops arriving**.")
para("We read the brief as four obligations: (1) distribute sensing and actuation so that no single node, router "
     "or cloud service is needed for local safety; (2) make at least one actuator decision depend on another "
     "node's measurement; (3) let each node that owns an actuator detect a lost peer and go safe by itself, "
     "because a partitioned node cannot receive a command; and (4) show all of this to an operator on a live "
     "dashboard that names the affected zone. The team's model keeps the brief's topology but changes the "
     "liquid. Three reservoirs are the source tanks, the cup is the destination tank, and the liquid is dyed "
     "water poured as drinks, so a pour has a visible success criterion: the cup must not overflow, and the "
     "pumps must not run dry. A fifth obligation came from the hardware itself: **a sensor reading can be "
     "wrong**, so every reading that could be wrong must be wrong in the safe direction.")
para("Figure 1 shows the resulting system. Node 1 (the brief's Node A) reads its three reservoir levels and "
     "switches three pumps. Node 3 (Node B) measures the cup and reports it 4 times per second while a pump runs. "
     "Node 2 (Node C) is the operator console and gateway. Each node broadcasts a JSON heartbeat every second over "
     "ESP-NOW and relays what it hears first-hand once, so Nodes 1 and 3 still reach each other through Node 2 when "
     "they are out of range. People order drinks from their phones over Wi-Fi: every node is an access point with "
     "the same name, address and dashboard page, so the dashboard keeps working with any one node switched off.")
figure(FIG / "fig1_block_diagram.png", "System block diagram. Solid arrows are wired signals inside a node, dashed "
       "arrows are ESP-NOW links, dotted arrows are Wi-Fi/HTTP to the dashboard, and bold arrows are the liquid "
       "path. The highlighted dashed arc is the cross-node control rule.", 6.4)
table("Brief requirements and how this design meets them", ["Brief requirement", "Implementation", "Status"], [
    ["≥ 3 ESP32 nodes, one zone each", "Node 1 pump station (A), Node 3 output (B), Node 2 control + gateway (C)", "Met"],
    ["No node, router or cloud needed for local safety", "ESP-NOW broadcast (no router); each actuator node decides locally; no Internet", "Met"],
    ["A control decision uses another node's measurement", "Node 1 stops its pump at Node 3's cup reading ≥ 90 %, and on a stale (> 1.5 s) cup reading", "Met"],
    ["Link awareness reported to the dashboard", "Every status carries the peers it hears (`alive`); the page and serial dashboard show ALIVE/LOST + time since heartbeat", "Met"],
    ["Disconnect: zone named + defined safe state", "Lost peer → SAFE: pumps off, alarm, `why` names the node and zone", "Met"],
    ["Multi-hop path shown on the dashboard", "One-hop relay; links show “direct” or “relayed by Node n”", "Met"],
    ["Node A: source level sensor + pump driver", "3 HC-SR04 ultrasonic level sensors, 3 relay modules, NO contact", "Met (milk sensor out of order, Section 6)"],
    ["Node B: destination level, leak sensor, servo valve", "Cup ultrasonic only. No leak sensor; no valve (the NO relay contact is the shutoff)", "Partly met; see Section 8"],
    ["Node C: gateway, ≥ 1 sensor, local alarm buzzer", "USB serial + web dashboard, joystick (operator input), buzzer", "Met (joystick as input sensor)"],
    ["Pump on own supply via driver; common ground", "Separate pump supply through relay COM–NO; supply − tied to ESP32 GND", "Met"],
    ["Reset or power loss leaves pump OFF", "NO contact; relay pins driven LOW first in setup(); 10 kΩ pull-downs specified", "Met"],
    ["JSON: node, zone, seq, uptime, readings, state", "`node`, `zone`, `seq`, `up`, readings (`lvl`/`cup`/`joy`), `state`, plus hop fields", "Met"],
    ["Local fail-safe without a dashboard command", "checkPeers() in Node 1 calls enterSafe() itself on a 3 s timeout", "Met"],
    ["Non-blocking code", "Cooperative millis() scheduler; radio callback only queues; watchdog 3 s; longest wait one 6 ms echo", "Met"],
    ["Analog inputs on ADC1 only", "Joystick on GPIO 32/35; the ultrasonic Echo inputs (32/33/34, 32) are digital but also stay on ADC1 pins", "Met"],
    ["No secrets in code, Wokwi or report", "MESH_SSID / MESH_PASSWORD are CHANGE_ME placeholders", "Met"],
    ["Justified message rate and payload", "1 Hz heartbeat, 4 Hz cup while pouring, ≤ 225 B frames (Section 2.4)", "Met"],
    ["Wokwi: node logic, hysteresis, SAFE, emulated peers + timeout", "Node 1 firmware + emulated Nodes 2/3 (Section 5; 11/12 build)", "Met"],
], [2.2, 3.6, 1.2])

# ====================================================================================== 2
heading("2. System Architecture and Circuit Description", 2)
sub("2.1 Division of responsibility")
para("Each node owns the hardware in its zone and is the only node that may act on it. That rule decides where "
     "every safety check lives. Node 1 owns the pumps, so the dry-run lock, the overflow stop, the stale-data "
     "stop and the lost-peer trip all run on Node 1 and need no message from anyone to take effect. Node 3 owns "
     "the cup sensor and only reports; Node 2 owns the operator's controls and only requests. A request (pour, "
     "acknowledge, stop) is a broadcast JSON message that Node 1 accepts or refuses, and it logs the reason "
     "either way.")
bullets([
    "Node 1, pump station (spec Node A). Three HC-SR04 ultrasonic sensors looking down into the coffee, milk and "
    "cream reservoirs, three relay modules switching three submersible pumps (one pump at a time), and a passive "
    "buzzer. It keeps the drink-order queue and pours a drink's ingredients in turn. A 3 s task watchdog resets it, "
    "with every relay off, if its loop ever stops running.",
    "Node 2, control center and gateway (spec Node C). Analog joystick menu (left/right picks the ingredient, "
    "up/down the volume, a click pours or acknowledges), OLED, passive buzzer alarm, and the text dashboard "
    "printed to a laptop over USB serial every second. It computes its own view of the system state and names "
    "the affected zone.",
    "Node 3, output (spec Node B). One HC-SR04 in the cup lid, an OLED (mounted upside down in the enclosure, so "
    "the firmware rotates it 180°), and an RGB status LED (orange, white or yellow while coffee, milk or cream "
    "pours; green when ready; flashing red on any error). Its cup percentage is the measurement that Node 1's "
    "control decision depends on.",
])
sub("2.2 Pin mapping and wiring")
para("Table 2 lists every signal connection on the three hardware nodes, taken from the pin constants in the "
     "three sketches and checked against the team's wiring guide (WIRING.md); Figure 2 draws the same "
     "connections. The only analog input left is the joystick, on ADC1 (GPIO 32 and 35), because ADC2 is shared "
     "with the Wi-Fi radio and returns invalid readings while ESP-NOW is active [1], [5]. The ultrasonic Echo "
     "lines are digital, and they stayed on the pins the strip sensors used. Strapping pins 0, 2, 5, 12 and 15 "
     "are avoided, so no attached part can change the boot mode.")
table("Pin Function Mapping (hardware, all three nodes)", ["Node", "ESP32 pin", "Component / pin", "Function / signal and notes"], [
    ["1", "GPIO 25", "Relay 1 IN (coffee)", "Digital out, active-HIGH; 10 kΩ pull-down to GND"],
    ["1", "GPIO 26", "Relay 2 IN (milk)", "Digital out, active-HIGH; 10 kΩ pull-down to GND"],
    ["1", "GPIO 27", "Relay 3 IN (cream)", "Digital out, active-HIGH; 10 kΩ pull-down to GND"],
    ["1", "GPIO 18 / 32", "HC-SR04 Trig / Echo (coffee)", "10 µs trigger pulse; echo pulse width timed with pulseIn()"],
    ["1", "GPIO 19 / 33", "HC-SR04 Trig / Echo (milk)", "Same; this sensor returns no echo (Section 6)"],
    ["1", "GPIO 23 / 34", "HC-SR04 Trig / Echo (cream)", "Same (34 is input-only, fine for Echo)"],
    ["1", "GPIO 13", "Passive buzzer I/O", "LEDC square wave: 2.7 kHz alarm, pour gurgle"],
    ["1", "VIN (5 V) / 3V3 / GND", "Relay and HC-SR04 Vcc / buzzer + / all −", "Relays and ultrasonics from 5 V; pump supply − tied to GND"],
    ["2", "GPIO 32", "Joystick VRx", "ADC1_CH4 (moved from GPIO 34, which read ~0 V on this board)"],
    ["2", "GPIO 35", "Joystick VRy", "ADC1_CH7 (input-only); rest position measured at boot"],
    ["2", "GPIO 27", "Joystick SW", "INPUT_PULLUP, LOW = pressed, 300 ms lock-out"],
    ["2", "GPIO 21 / 22", "OLED SDA / SCL", "I²C, address 0x3C"],
    ["2", "GPIO 25", "Passive buzzer I/O", "LEDC: alarm, melody, ready phrase"],
    ["2", "TX0 / RX0 (USB)", "USB-UART", "Serial dashboard, 115200 Bd"],
    ["3", "GPIO 18 / 32", "HC-SR04 Trig / Echo (cup)", "Sensor in the cup lid, looking down"],
    ["3", "GPIO 21 / 22", "OLED SDA / SCL", "I²C, address 0x3C; setRotation(2)"],
    ["3", "GPIO 25 / 26 / 27", "RGB LED R / G / B", "PWM (analogWrite); common anode on 3V3, LOW = on"],
    ["all", "3V3 / GND", "OLED, joystick, LED anode", "Signal parts on 3V3 even where the module pin says +5V"],
], [0.55, 1.35, 2.0, 3.6])
figure(FIG / "fig4_hw_wiring.png", "Hardware wiring of the three nodes (signal nets drawn, supply and ground as net "
       "labels). Source: the pin constants in the three sketches and the team's WIRING.md.", 6.5)
sub("2.3 Design notes on the power stage and sensors")
bullets([
    "The pump can only run while the ESP32 holds it on. Each pump is wired supply+ → relay COM → NO → pump+, so a "
    "de-energised relay (power loss, reset, crash, flashing) opens the circuit. Node 1's setup() drives all three "
    "relay pins to the OFF level before it does anything else, and the 10 kΩ pull-downs specified in the wiring "
    "guide hold the inputs LOW while the pins float during reset, as the brief requires.",
    "Pumps never draw current from the ESP32. They run from a separate supply whose negative is tied to ESP32 GND "
    "so the relay inputs and the sensors share one reference. A 1N4007 across each motor (stripe to +) "
    "clamps the inductive spike when the contact opens [13].",
    "Ultrasonics on 5 V. The HC-SR04 did not answer at all from 3V3 on Node 3, so all four run from VIN. Their "
    "Echo output is then a 5 V pulse; the wiring guide specifies a 1 kΩ / 2 kΩ divider on each Echo wire to bring "
    "it to 3.3 V. The bench boards have run without the divider, which is outside the ESP32's rating (Section 8).",
    "Why ultrasonic. The first build used resistive strip sensors read on ADC1. They were nonlinear (flat near "
    "full), covered only 5 cm of an 11.4 cm cup, and drifted 50–100 counts at a constant level as the strips "
    "polarised. An HC-SR04 measures the time of flight from above the liquid, so nothing touches the water and the "
    "reading is linear: distance = echo time × 0.1715 mm/µs (half the speed of sound, 343 m/s).",
    "Two-point calibration. On a separate test board, with the same sensor and cup, the plain speed of sound "
    "matched a ruler within 0.05 in from 2.25 in to 3.4 in of water, and the sensor still read correctly 17 mm "
    "from the surface. Resolution is about 3 mm. Each sensor therefore needs only two numbers: its distance at "
    "0 % (`EMPTY_MM`) and at 100 % (`FULL_MM`). Measured on Node 3 in its final position, the empty cup reads "
    "108 mm; the full line is set at 3 in of liquid (32 mm from the sensor). The reservoirs are the same cups "
    "with the same mounts, so they use the same numbers (Section 8 lists what that costs).",
    "Stray echoes fail safe. Echoes off the cup walls or lid sometimes come back late (the liquid looks farther "
    "away) and occasionally early. Each sensor keeps its last five pings and picks one by rank: the cup uses the "
    "2nd-shortest, so a stray errs “fuller” and the pour stops early; a reservoir uses the 2nd-longest, so a "
    "stray errs “emptier” and the pump locks early. If fewer than half the pings get an echo, the cup reads "
    "100 % and a reservoir reads 0 %, which stops or locks the pump.",
])
sub("2.4 Mesh, messages and rate justification")
para("**Why ESP-NOW instead of painlessMesh.** For three nodes, a full mesh library adds routing tables, "
     "time synchronisation and TCP-like sessions that the brief's warning about overloading the mesh applies to. "
     "ESP-NOW is a connectionless 802.11 vendor-action frame (up to 250 B payload) that needs no router, no "
     "association and, in broadcast mode, no pairing [3]. The team added the one feature it lacks, forwarding, in "
     "barista_mesh.h:")
bullets([
    "Send. Every message is broadcast with the sender's `node` id, a per-node sequence number `seq`, and hop count `h = 0`.",
    "Dedupe. Each node remembers the last `seq` accepted from each sender and ignores a repeat that arrives over the other path.",
    "Relay. A frame heard first-hand (`h = 0`) is rebroadcast once as `h = 1` with `v` = the relaying node. A hop-1 frame is never "
    "relayed again, so no frame can circulate. With three nodes, one hop is enough for any pair.",
    "Links. From the hop field each node knows whether it hears a peer directly or only through the third node "
    "(meshDirect() / meshVia()); that is the live topology the dashboard draws.",
    "Radio callback discipline. The receive callback runs in the Wi-Fi task, so it only copies the frame into a 16-slot "
    "ring buffer; parsing and every decision happen in loop() (meshLoop()).",
])
figure(FIG / "fig6_relay_sequence.png", "Multi-hop delivery when Node 1 and Node 3 are out of range: Node 2 relays "
       "Node 3's cup report once (h = 1, v = 2), Node 1 accepts it and stops the pump, and copies that "
       "return to their origin are discarded.", 6.2)
para("A typical message, as sent by Node 1 (captured from the three-node simulation of the 11/12 build; the "
     "`raw` field now carries the reservoir distances in mm instead of ADC counts):")
code(['{"node":1,"zone":"pump station","seq":145,"up":80925,"lvl":[100,0,100],"raw":[1400,900,1400],',
      ' "lock":[0,1,0],"pump":0,"state":"SAFE","why":"lost Node 2 (control)","alive":[3],"ip":"192.168.4.1","h":0}'])
table("Message types, rates and sizes", ["Message", "Sender", "Rate", "Content / size"], [
    ["Status (heartbeat)", "every node", "1 Hz", "header + readings + state + peers heard; largest 175 B"],
    ["Cup status (fast)", "Node 3", "4 Hz while Node 1 reports a pump running", "cup %, distance in mm; ~110 B"],
    ["Order queue", "Node 1", "every 2 s and on change", "up to 7 orders, 10-char names; worst case 225 B"],
    ["Event", "any", "on change only", "short text for the shared event log"],
    ["Command", "Node 2 / any web page", "on operator action", "pour, ack, stop, trip, next, drop, test"],
], [1.4, 1.2, 1.9, 2.8])
para("**Rate justification.** The heartbeat period sets how fast a lost node is detected: three missed "
     "heartbeats (3 s) is long enough to ride through an occasional lost broadcast, and short enough that a pump "
     "pouring at about 20 mL/s cannot overflow a cup that starts below 90 %. The cup reading is the only "
     "measurement in a fast loop, so only it speeds up, and only while a pump runs: at 4 Hz a pour overshoots "
     "the 90 % line by at most 20 mL/s × 0.25 s = 5 mL. Every payload fits in one frame (largest 225 B of "
     "250 B), so nothing is fragmented. Counting each node's relays, the system sends about 10 frames per "
     "second at rest and about 20 while pouring. At ESP-NOW's 1 Mb/s default rate that is roughly 2 ms of "
     "airtime per frame, under 4 % of the channel. Every access point is on the mesh channel (channel 1), "
     "because ESP-NOW and the AP share one radio; no node joins a router, so no router channel has to match.")
sub("2.5 Dashboard and drink orders")
para("The brief asks for a live dashboard fed by Node C. Node 2 prints a text dashboard on USB serial every "
     "second. Every node also serves the same web page from its own access point (same SSID, same address "
     "192.168.4.1), and a captive DNS answers any name, so http://barista.io works. The page polls /data, which "
     "returns the latest status of all three nodes, the link table and the 16-entry event log. When the node the "
     "phone is joined to goes off, the page switches to another node's address and carries on, which is what "
     "lets the dashboard report Node 2's own failure (Figure 11). The page shows each node ALIVE/LOST with time "
     "since its heartbeat, all sensor values, the pump state, the system state, the affected zone, the "
     "timestamped event log and the mesh paths, covering items (a)–(f) of the brief plus the topology.")
para("Guests see only two tabs: **Order** (enter a name, pick black coffee, latte, coffee & cream or a glass of "
     "milk) and **Live** (the system view). Node 1 keeps a queue of up to 7 orders, and the operator starts each "
     "one with a joystick click (Node 2's OLED shows who is next). The operator view at http://barista.io/#op adds "
     "Pour next, Remove, Acknowledge and the Test and System tabs, where each sensor's raw distance can be read "
     "for calibration. The page tells each guest when their drink is ready. Hiding the operator tabs is a "
     "convenience, not security: /cmd still accepts any command (Section 7).")
sub("2.6 Enclosure")
para("For the final build the three nodes, reservoirs and cup were moved into a 3D-printed, Keurig-style body "
     "(Figure 4): eight parts on seven plates for a Bambu H2C printer. The serving cup slides into a front bay "
     "under the head, which holds the cup sensor, the nozzles and Node 3's OLED. The three reservoir cups sit "
     "behind a divider, each with a labelled lid, a fill funnel and a cap for its ultrasonic sensor, and a tube "
     "from each rises over the divider into the head. The base holds Nodes 1 and 3. The deck clicks into the "
     "base, the walls click onto hooks in the deck, and the head slides down a dovetail rail, so the body "
     "assembles without screws or glue. Fixed sensor mounts are also what make the two-point calibration "
     "valid: the distance from each sensor to the bottom of its cup does not change between pours.")
fig_front = FIG.parent.parent / "pod_front.png"
fig_back = FIG.parent.parent / "pod_back.png"
fig_n[0] += 1
p = para(align="center", after=2, keep=True)
p.add_run().add_picture(str(fig_front), width=Inches(3.05))
p.add_run("   ")
p.add_run().add_picture(str(fig_back), width=Inches(3.05))
para(f"Figure {fig_n[0]}. Enclosure renders. Left, front: the cup bay under the head. Right, back: the three "
     "reservoirs with their sensor caps and fill funnels.", size=9.5, italic=True, align="center", after=10)

# ====================================================================================== 3
heading("3. Code Explanation", 2)
sub("3.1 Program structure: cooperative, non-blocking loops")
para("All three sketches use the same pattern: setup() initialises outputs to a safe level first, starts the "
     "radio and web server, and returns; loop() never blocks for long and runs each task when its millis() "
     "deadline passes (Table 4). The longest wait in a loop pass is one ultrasonic ping, which waits for its "
     "echo for at most 6 ms (`SONAR_TIMEOUT_US`, about 1 m of range). Node 1 pings one sensor per pass, every "
     "10 ms in turn, so each sensor pings every 30 ms and the echo of one has died out before the next sensor "
     "fires. No delay() call stalls the mesh stack, as the brief requires.")
table("Periodic tasks in loop()", ["Node", "Every loop", "Timed tasks"], [
    ["1", "feed watchdog, meshLoop(), webLoop(), checkPeers(), updatePour(), buzzer tone",
     "one ultrasonic ping 10 ms (each sensor 30 ms); readLevels() 200 ms; sendStatus() 1 s; sendQueue() 2 s; next ingredient 0.4 s after the last one"],
    ["2", "meshLoop(), webLoop(), checkPeers(), evalSystem(), music/alarm",
     "readJoystick() 20 ms; sendStatus() + printDashboard() 1 s; OLED 250 ms"],
    ["3", "meshLoop(), webLoop(), checkPeers(), updateView(), updateLed()",
     "ultrasonic ping 30 ms; readCup() + sendStatus() 1 s, or 250 ms while Node 1 reports a pump running; OLED 250 ms"],
], [0.6, 3.0, 3.7])
sub("3.2 Shared sensor code: barista_sonar.h")
para("Both sensor nodes use one header (Appendix A.7). sonarPing() sends a 10 µs trigger pulse, times the echo "
     "with pulseIn() and stores the distance in a 5-slot ring. sonarMm(rank) sorts the pings that got an echo and "
     "returns the one at the requested rank, or 0 when fewer than three of the five got an echo. sonarPct() maps "
     "a distance to a percentage between the two calibration distances and clamps it to 0–100 %. The rank is "
     "the only difference between the two uses: Node 3 asks for rank 1 (2nd-shortest), Node 1 for rank 3 "
     "(2nd-longest). A rank filter was chosen over an average because an average lets one wild echo move the "
     "reading, while a rank filter ignores it completely as long as it is the only one.")
sub("3.3 Node 1: the state machine and the pour")
para("Node 1's system state is a three-state FSM (Figure 5). It **boots into SAFE** with reason `boot`, so a "
     "node that resets mid-pour (watchdog, brownout, unplug) never restarts a pump by itself. The alarm stays "
     "quiet for a boot-time SAFE, since a fresh start is not a fault. checkPeers() marks a peer LOST when its last "
     "frame, direct or relayed, is 3 s old and calls enterSafe(), which switches every relay off, broadcasts the "
     "reason and starts the 2.7 kHz alarm. handleAck() leaves SAFE only if Node 3 is alive. updateState() then "
     "picks NORMAL, or DEGRADED if a reservoir is locked or Node 2 is missing.")
para("readLevels() applies the dry-run lock every 200 ms. A reading below 10 % locks that pump at once. "
     "Unlocking takes two conditions: the level must be above 20 % (hysteresis) and must have stayed above it "
     "for 1 s (`LEVEL_UNLOCK_MS`). The second condition was added on 12/08, after a single stray echo made an "
     "empty coffee reservoir read 40 % and unlocked its dry pump for 0.2 s. Locking stays immediate, because a "
     "false lock only pauses a pour, while a false unlock can run a pump dry.")
figure(FIG / "fig2_node1_fsm.png", "Node 1 system-state FSM, as implemented by updateState(), readLevels(), "
       "checkPeers(), enterSafe() and handleAck(). *The alarm sounds in SAFE except after a boot.", 6.4)
para("A pour is a timed relay pulse: t = V / Q, where Q is FLOW_ML_PER_S for that pump. handlePour() refuses "
     "the request, and logs why, unless every guard in Figure 6 passes. While the relay is closed, updatePour() "
     "checks three stop conditions every loop: Node 3's cup reading at 90 % or more, no cup report for 1.5 s, "
     "and the time being up. readLevels(), the state machine and the dashboard's Stop button can also stop the "
     "pump. An order is a drink recipe (for example, a latte is 30 mL coffee then 45 mL milk): advanceOrder() "
     "pours each non-zero ingredient in turn with a 0.4 s gap and rechecks SAFE, the locks and the cup before "
     "each one.")
figure(FIG / "fig3_pour_flow.png", "Pour request guards (handlePour) and the per-loop stop checks (updatePour) on Node 1.", 3.6)
sub("3.4 Node 2 and Node 3")
para("Node 2 measures the joystick's rest position at boot (16 samples per axis) and treats a push as a "
     "deviation of more than 700 counts from rest, re-arming only after the stick returns within 300 counts. "
     "This handles joysticks that do not rest at mid-scale and gives one step per push. A click sends `ack` in "
     "SAFE, otherwise `next` (naming the order id, so a duplicated copy is ignored) when orders wait, otherwise "
     "`pour` with the menu's ingredient and volume. evalSystem() derives the system state from what Node 2 hears "
     "and names the affected zone, for example \"output (Node 3) LOST\" or \"pump station: lost Node 2 (control)\". "
     "Node 3 pings its sensor every 30 ms, converts the 2nd-shortest of the last five pings with "
     "sonarPct(mm, 108, 32), and drives the RGB LED with 8-bit PWM through analogWrite().")
sub("3.5 Robustness features added after bench testing")
bullets([
    "Task watchdog. esp_task_wdt is set to 3 s with panic-on-timeout; loop() feeds it every pass. If electrical noise "
    "freezes Node 1 with a relay closed (seen twice with the cream pump), the chip resets and setup() switches all "
    "relays off. The next boot logs the cause from esp_reset_reason() (watchdog, brownout or crash).",
    "Passive-buzzer tones. A passive buzzer is silent on a DC level, so alarms and music use the LEDC peripheral "
    "(ledcAttach / ledcWriteTone) to produce a square wave. musicUpdate() computes the current note from elapsed "
    "time and never blocks.",
    "Duplicate-safe commands. Orders carry a random key and `next` carries the order id, so a command delivered "
    "twice (once direct, once relayed) runs once.",
    "Rank-filtered ultrasonics and the 1 s unlock hold (Sections 3.2 and 3.3).",
])
sub("3.6 Libraries")
para("ArduinoJson 7 (serialisation and parsing) [6]; Adafruit SSD1306 and GFX (OLEDs) [10]. From the ESP32 board "
     "package: esp_now, WiFi, WebServer, DNSServer, esp_task_wdt and LEDC [3]–[5]. The ultrasonic code uses only "
     "pulseIn() and digitalWrite() from the Arduino core [9]. The dashboard page is gzip-compressed into "
     "dashboard_html.h by dashboard_src/build_assets.py, which also copies the shared headers into each sketch "
     "folder so the three nodes cannot drift apart.")

# ====================================================================================== 4
heading("4. Sustainability Logic Justification", 2)
para("Sustainability in this system means not wasting water, not destroying equipment, and not using more "
     "energy or radio time than the job needs. Every threshold below exists to prevent one of those losses, "
     "and each was chosen from the physical geometry, from measured sensor behaviour or from the timing of the loop.")
table("Control parameters and their justification", ["Parameter", "Value", "Justification"], [
    ["Dry-run lock / unlock", "< 10 % / > 20 % held 1 s", "The 10-point band keeps a level near the threshold from "
     "toggling the relay (Figure 7). The 1 s hold: an empty reservoir read 103–117 mm from ping to ping, with one "
     "stray at 77 mm (40 %); a full second above 20 % is 33 pings, which one stray cannot fake. After the fix, "
     "no false unlock in 20 s of watching."],
    ["Calibration", "0 % = 108 mm, 100 % = 32 mm", "Measured on the cup in its final mount; the reservoirs are the same "
     "cups and mounts. Linear in between (bench check: within 0.05 in of a ruler)."],
    ["Cup full", "90 % (≈ 2.7 in of liquid)", "The 100 % line is 3 in of liquid, well below the lip; stopping at 90 % "
     "leaves room for the ≤ 5 mL overshoot at 4 Hz reporting, the ~3 mm sensor resolution and a margin to carry the cup."],
    ["Ping selection", "cup: 2nd-shortest of 5; reservoir: 2nd-longest of 5", "A single stray echo is discarded; two "
     "or more push the reading toward the safe side (cup fuller, reservoir emptier)."],
    ["No echo", "cup 100 %, reservoir 0 %", "A sensor that is unplugged, misaimed or broken stops the pour or locks "
     "the pump instead of reading “empty cup” or “full reservoir”."],
    ["Stale cup data", "1.5 s", "6 missed 250 ms reports. Shorter than the 3 s LOST timeout, so a pour stops on missing "
     "data before the node is even declared lost: at 20 mL/s that bounds a blind pour to 30 mL."],
    ["Peer LOST", "3 s (3 heartbeats)", "Tolerates a lost broadcast or two without false trips; fast enough to name the zone "
     "on the dashboard within a few seconds."],
    ["Heartbeat", "1 Hz (4 Hz cup while pouring)", "Detection time vs. airtime: under 4 % channel use (Section 2.4)."],
    ["Max pour", "300 mL", "Larger than the cup; rejects nonsense requests."],
    ["Watchdog", "3 s", "Same as LOST: a frozen Node 1 resets before its peers would declare it lost."],
    ["Flow rate Q", "20 mL/s (default, not yet measured)", "Sets pour time; the 90 % stop and the level locks are the "
     "physical backstops while Q is uncalibrated."],
], [1.5, 1.7, 4.1])
figure(FIG / "fig8_hysteresis.png", "Dry-run lock with hysteresis, from the host run of the Wokwi sketch (11/12 build, "
       "before the 1 s hold): the coffee level drops to 7 % (locked), rises to 17 % (still locked: inside the band), "
       "and unlocks only at 24 %. The final firmware unlocks 1 s later still.", 6.3)
sub("Protection strategy")
bullets([
    "Never pour blind. A pour needs a fresh cup reading: if Node 3 goes silent, the pump stops within 1.5 s and "
    "Node 1 goes SAFE at 3 s. Measured in simulation: the pump stopped 1.4 s after Node 3 went off (Figure 9).",
    "The actuator owner decides. Node 1 does not wait for a dashboard command to stop; a partitioned node cannot "
    "receive one.",
    "Missing or doubtful information fails toward stopped. A boot, a watchdog reset, a lost peer, a lost relay, "
    "a missing echo and a stray echo all end with the pump off or locked.",
    "Degrade instead of stopping when it is safe. A low reservoir locks only its own pump (the others still pour), "
    "and losing Node 2 (operator console) is survivable: after an acknowledgement from any node's web page the "
    "system runs DEGRADED. Losing Node 3 is not survivable, because its reading is what makes a pour safe. The "
    "final build shows this in practice: with the milk sensor out of order, milk is locked and coffee and cream "
    "still pour.",
    "Pour only what is needed. Each pour is a computed volume, and an order's ingredients are poured "
    "back to back with no idle pumping, so no water is spilled and no pump runs idle.",
])
sub("Leaving the safe state: operator acknowledgement, not automatic recovery")
para("The brief allows either an operator acknowledgement or automatic recovery after a hold time. We chose "
     "acknowledgement because a trip usually happens mid-pour: when Node 3 or Node 2 drops out during a "
     "pour, the cup holds an unknown amount and the order is in an unknown state. Resuming automatically after "
     "the node returns could pour a second drink into a full cup or restart an order nobody is watching. An "
     "acknowledgement puts a person in the loop who can see the cup. The acknowledgement is also gated: Node 1 "
     "rejects it while Node 3 is still lost (\"ACK rejected: Node 3 still LOST (no cup reading)\"), so the "
     "operator cannot override the one measurement that makes pouring safe. A transient fault also costs "
     "something: one click on the joystick or the dashboard.")

# ====================================================================================== 5
heading("5. Simulation Setup", 2)
para("The brief requires a Wokwi simulation of the node-level logic (sensor reading, actuator control, the pump "
     "rule with hysteresis, and the full state machine including SAFE), with the peer messages emulated and a "
     "simulated peer timeout that triggers SAFE. Wokwi cannot run three ESP32s on one ESP-NOW channel, so the "
     "project runs **Node 1's firmware on one simulated ESP32** and emulates Nodes 2 and 3 on the same chip. "
     "The Wokwi project was built for the 11/12 deliverable, when the reservoirs still used analog strip sensors "
     "(simulated by slide potentiometers). It was not ported to the ultrasonic sensors; the state machine, "
     "pour logic and mesh handling it validates are unchanged apart from the 1 s unlock hold.")
table("Files of the Wokwi project (11/12 build)", ["File", "Origin", "Role"], [
    ["sketch.ino", "node1_pump_station.ino, commit 03671bb", "Node 1 firmware, unchanged except LEVEL_RAW (the pot covers 0–4095 linearly)"],
    ["barista_music.h", "unchanged", "Alarm tone and pour sound (LEDC)"],
    ["barista_mesh.h", "simulation version", "The hardware queue, dedupe, relay and link code, with the radio replaced by emulated Node 2 / Node 3"],
    ["barista_web.h", "simulation version", "The hardware event log and drink menu; the web page replaced by a Serial dashboard + Serial commands"],
    ["diagram.json, libraries.txt", "new", "Circuit (Figure 8); ArduinoJson"],
], [1.6, 2.1, 3.6])
para("**How the peers are emulated.** The emulated nodes are a timed generator: Node 2 sends its status every "
     "second and Node 3 sends the cup level every second, or every 250 ms when Node 1 reports a pump running. "
     "Each sends the same JSON its real firmware sends, and each frame enters through meshRecv(), the function "
     "the radio callback calls on hardware. Node 1's own dedupe, link-tracking and decision code therefore "
     "handles every frame. Both emulated nodes also relay each other's frames, as on hardware, so Node 1 sees "
     "and discards real duplicates. Node 3's cup reading comes from a cup model that fills at the pump's flow "
     "rate while a relay is closed. The emulated peers hear Node 1's broadcasts and run their real state logic "
     "(Node 2's evalSystem(), Node 3's updateView() and LED colours). Slide switches cut a peer's power, which "
     "stops its heartbeats and produces the peer timeout, or move Node 3 out of Node 1's range so that its "
     "frames arrive only through Node 2's relay.")
figure(FIG / "fig5_wokwi_circuit.png", "Wokwi circuit generated from diagram.json (every net in the figure is "
       "asserted against the file). Left: Node 1's pins in the 11/12 build. Right: simulation-only controls for "
       "the emulated peers.", 6.4)
sub("Inputs and how outputs are observed")
bullets([
    "Inputs. Three slide pots set the reservoir levels (GPIO 32/33/34). Switches on GPIO 19, 21 and 22 control Node 2 "
    "power, Node 3 power and Node 3 range; the green button is the joystick click and the blue button empties the "
    "cup. Serial commands: pour <ing> <mL>, ack, stop, trip, order <name> <drink>, next, n2/n3/far on|off, cup, freeze.",
    "Outputs. The three relay modules switch a 220 Ω + LED \"pump\" through their NO contact (orange, white, yellow). "
    "The buzzer sounds the 2.7 kHz alarm in SAFE, and the RGB LED mirrors Node 3's status LED. The Serial "
    "dashboard prints every 5 s and on any state change: each node ALIVE/LOST with time since its heartbeat, the "
    "levels and locks, cup %, pump and relay states, system state, the affected zone, the mesh paths and the "
    "timestamped event log.",
])
sub("Host verification and the browser demo")
para("Because a Wokwi run cannot be scripted from the command line without a paid token, the same Wokwi files "
     "were also compiled on a PC against small stubs of the Arduino API and driven through the same pins and "
     "Serial commands a user would use. This produced the Serial transcript, the data behind Figures 7 and 9, "
     "and the results in Table 9. The team repository's harness (harness/test.cpp) does the same for all three "
     "real sketches together over a fake ESP-NOW bus. For the final presentation the team added a third "
     "simulation, docs/demo/index.html: the real dashboard page running in a browser against a JavaScript model "
     "of the three nodes with the same rules, with a guided ten-step fault tour. It is the backup if the hardware "
     "misbehaves during a demo; it is a demonstration aid, not a verification of the firmware.")

# ====================================================================================== 6
heading("6. Results and Verification", 2)
para("Verification has five layers: a compiler check of every build, a three-node simulation of the real "
     "firmware, the Wokwi project run on the host, the class demonstration on 11/12, and bench tests of the "
     "ultrasonic sensors in December. Each simulated test case's expected behaviour was taken from a trace of the "
     "code, and its observed behaviour from the program's own log or pin state. The simulations were run on the "
     "11/12 build; the changes since then (ultrasonic sensors, the unlock hold) were tested on the bench, as "
     "listed in Table 10.")
table(f"Build results at the final commit {COMMIT} (arduino-cli, esp32:esp32 3.3.12, generic ESP32 Dev Module)",
      ["Sketch", "Flash", "RAM (globals)", "Result"], [
    ["node1_pump_station", "1,003,422 B (76 %)", "53,128 B (16 %)", "Compiles, no errors"],
    ["node2_control_center", "1,039,674 B (79 %)", "54,368 B (16 %)", "Compiles, no errors"],
    ["node3_output", "1,025,435 B (78 %)", "54,020 B (16 %)", "Compiles, no errors"],
], [2.6, 1.6, 1.4, 1.7])
harness = [l[4:].strip() for l in (VER / "harness_three_nodes.txt").read_text().splitlines() if l.startswith("ok  ")]
table("Three-node firmware simulation (harness/test.cpp: the three real sketches on a fake ESP-NOW bus; 11/12 build)",
      ["#", "Scenario (asserted behaviour)", "Result"], [[str(i + 1), h, "PASS"] for i, h in enumerate(harness)],
      [0.4, 6.0, 0.9], size=8.5)
para(f"All {len(harness)} scenarios passed on the 11/12 build. The run also reported one receive-queue drop on "
     "Node 3 out of 1,271 frames, when a rebooting Node 1 sends a burst from setup() that Node 2 relays faster than "
     "Node 3's loop drains its 16-slot queue. The dropped frame is a duplicate or a status that the next heartbeat "
     "replaces, but it is a real limit on burst size (Section 8). **The harness does not build at the final "
     "commit:** its Arduino and ArduinoJson stubs fell behind the firmware (about 20 compile errors; ultrasonic "
     "stubs and tests were added but the rest is unfinished), so these scenarios have not been rerun against the "
     "ultrasonic firmware.", after=8)
para("Table 9 lists the Wokwi project's test cases. Each was driven through the simulated pins and Serial "
     "commands, with two invariants checked every 5 ms of simulated time: never two pumps at once, and no relay "
     "closed in SAFE.")
table("Test cases and outcomes: Wokwi project (Node 1 firmware with emulated Nodes 2 and 3; 11/12 build)",
      ["#", "Steps / inputs", "Expected behaviour (from the code)", "Observed (log / pins)", "Result"], [
    ["T1", "Power on; pots at 70 %", "SAFE (why = boot), alarm silent, peers ALIVE ≤ 3 s, levels 70 %", "SAFE, quiet; Nodes 2/3 ALIVE at 0.3/0.6 s; 70/70/70 %", "PASS"],
    ["T2", "Green button (joystick click)", "Node 2 sends ack → NORMAL", "\"ACK accepted - leaving SAFE\"; Node 2 view NORMAL", "PASS"],
    ["T3", "pour milk 80", "Relay GPIO 26 on for 80/20 = 4.0 s", "\"80 mL = 4000 ms\"; off at \"pour done\"; 80 mL in cup", "PASS"],
    ["T4", "pour coffee 250", "Stops when Node 3 reports ≥ 90 % (≈ 166 mL)", "\"cup full (Node 3)\" at 12.1 s; 170 mL (93 %); next pour refused", "PASS"],
    ["T5", "Coffee pot 7 % → 17 % → 24 %", "Lock < 10 % (DEGRADED), stay locked at 17 %, unlock > 20 %", "Locked at 7 %, still locked at 17 %, unlocked at 24 %; cream poured while DEGRADED", "PASS"],
    ["T6", "pour coffee 120; Node 3 switch off at 0.6 s", "Stale stop ≤ 1.5 s, SAFE at 3 s, alarm, zone named; ACK rejected until Node 3 back", "Pump off at 2.0 s (stale), SAFE at 3.5 s, 2.7 kHz alarm, \"OUTPUT zone (Node 3)\"; ACK rejected, accepted after recovery", "PASS"],
    ["T7", "Node 2 switch off", "SAFE (lost Node 2); click ignored; web ACK → DEGRADED; pours work", "SAFE 2.3 s after switch; \"ACK accepted - running without Node 2\"; 40 mL pour done; NORMAL when Node 2 back", "PASS"],
    ["T8", "Node 3 range switch: out of range", "Node 3 still ALIVE via Node 2; path \"relayed by Node 2\"; cup stop still works", "Path relayed by Node 2 after 2.2 s; milk 250 → \"cup full (Node 3)\" at 170 mL", "PASS"],
    ["T9", "Node 2 off while Node 3 out of range", "Both peers lost → SAFE; back in range → links direct", "SAFE 2.0 s after; after ACK, Node 3 direct again", "PASS"],
    ["T10", "order Ana latte, order Sam black, click", "Coffee 30 mL (1.5 s), 0.4 s gap, milk 45 mL (2.25 s), ready", "Coffee on 71.9 s, milk 73.8 s, \"order #1 ready: Ana's Latte\"; 1 order left", "PASS"],
    ["T11", "trip, then ack; count duplicates", "SAFE (tripped) → NORMAL; relayed copies dropped", "Both transitions; no command or order logged twice; Node 1 relayed 225 first-hand frames, 0 receive drops", "PASS"],
], [0.4, 1.45, 2.0, 2.4, 0.6], size=8)
figure(FIG / "fig7_fault_timeline.png", "Test T6 (Node 3 lost mid-pour), plotted from the logged run: the pump stops "
       "on stale cup data 1.4 s after Node 3 goes silent, before Node 3 is declared LOST; SAFE and the alarm follow "
       "at the 3 s timeout, and only an acknowledgement after Node 3 returns restores NORMAL.", 6.4)
sub("Serial Monitor excerpt (Wokwi project, test T6; Node 1's once-per-second levels line removed)")
tr = (VER / "sim_serial_transcript.txt").read_text().splitlines()
a = next(i for i, l in enumerate(tr) if "typed: pour coffee 120" in l)
b = next(i for i, l in enumerate(tr) if "ACK rejected" in l)
ex = [l for l in tr[a + 1:b + 1] if "levels raw" not in l and not l.startswith(">>>") and l.strip()]
starts = [i for i, l in enumerate(ex) if "MESH BARISTA DASHBOARD" in l]
ends = [i for i, l in enumerate(ex) if l.startswith("=====") and "DASHBOARD" not in l]
first_end = next(e for e in ends if e > starts[0])
ex = ex[:starts[0]] + ex[first_end + 1:]
s2 = next(i for i, l in enumerate(ex) if "MESH BARISTA DASHBOARD" in l and "SAFE" in ex[i + 1])
ev = next(i for i in range(s2, len(ex)) if ex[i].startswith("EVENTS:"))
e2 = next(i for i in range(ev, len(ex)) if ex[i].startswith("====="))
ex = ex[:ev + 1] + ["      ..."] + ex[e2 - 6:]
ex = [l for k, l in enumerate(ex) if not ("MESH BARISTA DASHBOARD" in l and k > s2)]
ex = ex[:next(i for i in range(s2 + 1, len(ex)) if "AFFECTED ZONE" in ex[i] and i > s2 + 2) - 1] if any("AFFECTED ZONE" in l for l in ex[s2 + 3:]) else ex
code(ex, size=7)
figure(FIG / "fig9_dashboard_normal.png", "The web dashboard (11/12 version, served by the firmware) rendering "
       "/data captured from the three-node simulation while milk pours: all zones OK, pump running, every node "
       "ALIVE, links direct.", 5.3)
figure(FIG / "fig10_dashboard_node2_lost.png", "The same page served by Node 1 after Node 2 (the gateway) is switched "
       "off: SAFE, \"Affected zone: control (Node 2) LOST\", Node 2 LOST 7.1 s ago, all pumps OFF, and the event "
       "log as Node 1 saw it. The page moved to Node 1 by itself.", 5.3)
sub("Hardware results")
para("The three-node system was demonstrated live in class on 11/12/2026 with the strip sensors: pours from the "
     "joystick, the cup-full stop, and nodes disconnected to show SAFE and the affected zone. Table 10 lists "
     "what was measured on hardware after the switch to ultrasonic sensors (12/07–12/08), and what was not.")
table("Hardware measurements and checks, December build", ["Check", "Result", "Status"], [
    ["Ultrasonic vs. ruler (test board, cup with sensor in lid)", "Within 0.05 in from 2.25 in to 3.4 in of water; reads down to 17 mm from the sensor; ~3 mm resolution", "Measured"],
    ["Empty cup distance, Node 3 in final position", "108 mm (≈ 4.2 in to the inside bottom)", "Measured"],
    ["Empty cup quirk", "Sometimes reads 98 mm (13 %): an early echo near the bottom. Errs fuller, so it is safe", "Observed"],
    ["Reservoir noise, empty (coffee / cream)", "Coffee 103–117 mm with one stray at 77 mm; cream 97–127 mm", "Measured"],
    ["False unlock before the 1 s hold", "Stray 77 mm read showed coffee at 40 % and unlocked its dry pump for 0.2 s", "Observed, fixed"],
    ["1 s unlock hold", "No false unlock in 20 s of watching the empty reservoirs", "Verified"],
    ["Milk reservoir sensor (Trig 19 / Echo 33)", "No echo (always 0 mm): reads 0 %, pump locked, system DEGRADED. Treated as out of order", "Open"],
    ["Cream pump noise", "Starting it froze Node 1 twice (once with the relay closed); the watchdog reset it to SAFE with pumps off", "Mitigated, not fixed"],
    ["Pump flow rates", "Still the 20 mL/s default; no pour-accuracy figure", "Not measured"],
    ["End-to-end cup stop with the ultrasonic sensor", "Should stop at ≈ 2.7 in of liquid", "Not yet run"],
    ["Order queue on hardware with phones", "Planned dry run with 2–3 phones", "Not yet run"],
], [2.3, 3.9, 1.1], size=8.5)
sub("Verification note")
para("What this evidence does not show should be stated plainly. The Wokwi project was not run inside wokwi.com "
     "for this report and no public share link was saved: its results come from compiling the identical files "
     "on a PC, and Figure 8 is generated from diagram.json, not a Wokwi screenshot. Both simulations predate the "
     "ultrasonic sensors, and the harness does not currently build. The ESP-NOW radio itself, RF range and the "
     "sensors are only exercised on hardware, and the reservoir calibration is borrowed from the cup rather "
     "than measured in place. Without measured flow rates there is no pour-accuracy figure.")

# ====================================================================================== 7
heading("7. Discussion of Engineering Concepts", 2)
sub("Time-of-flight sensing and rank filtering")
para("An HC-SR04 sends a 40 kHz burst and raises its Echo pin until the reflection returns, so the pulse width is "
     "the round-trip time. At 343 m/s the one-way distance is 0.1715 mm per microsecond of pulse. pulseIn() "
     "measures the width in microseconds, so 3 mm of resolution corresponds to about 17 µs, well within its "
     "accuracy. The weak point is not timing but reflection: in a narrow cup the burst also bounces off the "
     "walls, so some pings measure a longer path and a few an earlier one. That error is not Gaussian noise, so "
     "averaging is the wrong tool; one wild echo would move the mean. A rank (order-statistic) filter, of which "
     "the median is the best-known case, ignores outliers entirely. Choosing the rank off-centre "
     "(2nd-shortest or 2nd-longest of five) builds the safe direction into the filter itself.")
sub("ADC: the ADC1/ADC2 constraint and the strip sensors")
para("The ESP32's SAR ADC returns 12-bit codes (0–4095) with the default 11 dB attenuation [2], [5]. ADC2 shares "
     "hardware with the Wi-Fi driver and cannot be read while the radio is on, which in a mesh is always, so "
     "every analog input is on ADC1. The strip sensors used by the first build showed why averaging alone is "
     "not enough: 16 to 32 samples cut the random noise (single samples jumped by about 100 counts) by about √N, "
     "but could not remove drift as the strips polarised and corroded while powered. That drift, and their "
     "nonlinear response near full, are why they were replaced.")
sub("Timers and hardware PWM (LEDC)")
para("The LEDC peripheral produces the buzzer tones (a 50 % duty square wave at the note frequency, "
     "ledcWriteTone()) and the RGB LED's 8-bit duty cycles. Common-anode wiring inverts the duty cycle (255 − "
     "value), and a passive buzzer needs the AC drive because a DC level produces at most a click. All timing "
     "above the peripheral level is millis()-based, which wraps safely because every comparison is a "
     "subtraction of unsigned values.")
sub("Finite-state machines, hysteresis and guard conditions")
para("Node 1's behaviour is a Moore-style FSM whose outputs (relays, alarm) depend on the state, with guards on "
     "every transition (Figure 5). Hysteresis appears in two forms. The 10 %/20 % reservoir band separates the "
     "lock and unlock levels, and the 1 s hold adds hysteresis in time, so the unlock needs both a level and a "
     "duration. The joystick's 700/300-count push/re-arm thresholds give one step per push. The pour itself is a "
     "guarded sequence (Figure 6) whose stop conditions are evaluated every loop, so the worst-case reaction "
     "time is one loop plus one report period.")
sub("Distributed systems: heartbeats, partitions and local autonomy")
para("A node cannot tell a dead peer from a broken link; it only sees silence. The design therefore uses "
     "timeouts (heartbeat failure detection) and puts the safe action at the node that owns the actuator, so "
     "safety holds under any partition. A partitioned Node 1 stops its own pumps, and the dashboard on any "
     "surviving node names what it can no longer hear. The one-hop relay is a minimal flooding protocol: the "
     "hop limit acts as a time-to-live, and per-sender sequence numbers suppress duplicates. Its cost is that "
     "each frame is transmitted up to three times, which is why the message rate is kept low (Section 2.4).")
sub("Interrupt context and the producer–consumer queue")
para("ESP-NOW delivers frames in a callback on the Wi-Fi task. Parsing JSON or touching the relays there would "
     "race with loop(), so the callback only copies the bytes into a single-producer, single-consumer ring "
     "buffer, and loop() drains it. A full buffer drops the frame and counts it (meshDropped), which the "
     "dashboard shows. The task watchdog is the last line of defence: it turns a hung loop (the observed "
     "failure under motor noise) into a reset into a known-safe state.")
sub("Serial buses")
para("Both OLEDs are on I²C (SDA 21, SCL 22, 0x3C). The dashboard on Node 2 uses UART over USB at 115200 Bd. "
     "One dashboard frame is about 1.5 kB, about 0.13 s of line time per second, so printing it does not starve "
     "the loop.")
sub("Cyber-physical security")
para("This is a security course, and the prototype is not secure. ESP-NOW broadcast frames are unencrypted and "
     "unauthenticated (ESP-NOW encryption applies only to unicast peers [3]), and /cmd accepts any command from "
     "anyone on the Wi-Fi; hiding the operator tabs from guests does not change that. The network is open "
     "during demos so the audience can order. An attacker in range could forge `pour`, `trip` or `ack` "
     "commands, or forge Node 3 heartbeats. The last is the worst case: a forged \"cup 0 %\" from a dead Node 3 "
     "would defeat both the overflow stop and the lost-node trip. Some defaults fail safe (forged high cup "
     "readings or trips only stop pumps), but the dangerous direction is open. Mitigations: authenticate every "
     "frame with an HMAC over the JSON under a shared key, and keep a replay window of sequence numbers per "
     "sender; use WPA2 on the access points and a login or token on /cmd; and limit the rate of commands.")

# ====================================================================================== 8
heading("8. Lessons Learned, Troubleshooting and Limitations", 2)
para("The common thread of the lessons below: **check the physical thing, not the signal that says it "
     "happened**. A relay click, a sensor count and a CAD dimension all looked right and were not.")
sub("Engineering challenges encountered")
bullets([
    "A clicking relay does not prove the pump has power. In the first bench test the relays clicked and the pumps "
    "did not run. The pump circuit (COM vs NO, flyback diode direction, supply) needed its own test, so the "
    "wiring guide now tests a pump straight from its supply.",
    "A stable sensor count does not mean a stable level. The strip sensors drifted 50–100 counts with the water "
    "standing still. Rather than fight the chemistry, the team replaced them with ultrasonic sensors, which do "
    "not touch the liquid and need only a two-point calibration.",
    "Ultrasonic sensors fail in quiet ways. On Node 3 the HC-SR04 returned nothing from 3V3 and only worked from "
    "5 V, and a sensor tested facing up, or wired one pin over, also reads as no echo. Making “no echo” read as "
    "the unsafe extreme turned each of these mistakes into a stopped pump rather than an overflow.",
    "One stray reading is enough to do damage. A single 77 mm echo unlocked a dry pump for 0.2 s. The fix (a 1 s "
    "hold before unlocking) came from watching the raw distances on the dashboard, which is why every sensor's "
    "raw value is on the Test tab.",
    "A CAD dimension is not a part. The cups we bought were wider than the CAD model, so printed collars and lid "
    "adapters make them fit without reprinting the deck. The first print of the walls failed at the overhang "
    "under the head; it was flipped, and a separate head-mount patch clips into the existing snap windows.",
    "A dead ADC pin. GPIO 34 on Node 2's board read about 0 V even with a new joystick attached; raw readings shown "
    "on the dashboard found it, and the X axis moved to GPIO 32.",
    "Joysticks do not rest at mid-scale. Fixed thresholds around 2048 misread pushes, so the rest position is "
    "measured at boot and pushes are detected relative to it.",
    "Motor noise froze Node 1 with a relay closed (twice, with the cream pump). The task watchdog now resets it "
    "into SAFE with every pump off and logs the reset reason. The root cause (flyback diode, short ground, 0.1 µF "
    "across the motor, routing) is still open.",
    "Passive buzzers are silent on a DC level. The original alarm was inaudible, and the fix was to generate a tone with LEDC.",
    "Know which board you are flashing. USB serial ports reshuffle when boards are replugged, and Node 2 was once "
    "flashed with Node 1's firmware. The team now reads each port's serial output (each node prints a "
    "recognisable line) right before every upload.",
    "A full mesh library was more than three nodes needed. ESP-NOW broadcast plus a 160-line relay (barista_mesh.h) "
    "was simpler to reason about, test and show on the dashboard than painlessMesh's routing and time sync.",
    "Tests must follow the firmware. The host harness fell behind the firmware twice; the second time it was not "
    "brought back before this report (Section 6).",
])
sub("Limitations")
bullets([
    "No pour-accuracy figure. FLOW_ML_PER_S is the 20 mL/s default for every pump, so pour volumes are estimates. "
    "The 90 % cup stop and the reservoir locks are the physical backstops.",
    "Milk is out of order. Its ultrasonic gets no echo, so milk reads 0 %, its pump stays locked and the system "
    "shows DEGRADED. The likely causes are its wiring, its VIN/GND or its aim.",
    "Borrowed reservoir calibration. With the cup's 108 mm empty point, 0 % is the bottom of the cup, not the "
    "pump's ~1 cm pickup level. The 10 % lock therefore trips at about 7.6 mm of liquid, so a pump can draw a "
    "little air before it locks. Measuring each reservoir in place, or raising the band to 15 %/25 %, fixes it.",
    "The cause of the reservoir sensors' ~14 mm jumps (echoes off the walls, or the three sensors hearing each "
    "other) has not been investigated.",
    "Echo level. The HC-SR04 Echo output is 5 V on 3.3 V inputs; the wiring guide specifies a divider that the "
    "bench build does not yet have.",
    "No valve and no leak sensor. The brief's Node B has a servo valve and a leak sensor; this build has neither. "
    "SAFE stops flow by opening the pump relays. If the outlet tubing ever sits below a reservoir's surface, a "
    "stopped pump could still siphon, which a valve would block.",
    "Node 2's sensor is the operator joystick, not a process sensor. The brief allows redistribution with "
    "instructor approval.",
    "The duplicate filter keeps only the last sequence number per sender, so a relayed copy that arrives after a "
    "newer frame is processed twice. Orders and `next` are protected by keys; the demo-only `deaf` toggle is not.",
    "The receive queue holds 16 frames, which a reboot burst can overflow (1 drop in 1,271 frames in simulation).",
    "The Arduino WebServer can block for up to about 5 s on a slow phone, which is longer than the 3 s watchdog.",
    "The order queue lives in Node 1's RAM, so a reset empties it.",
    "Security, as discussed in Section 7: no authentication on the radio or on the dashboard.",
    "Test coverage. The simulations cover the 11/12 build; the harness does not build at the final commit and the "
    "Wokwi project was not ported to the ultrasonic sensors.",
])
sub("Future enhancements, including the instructor's feedback from the 11/12 presentation")
bullets([
    "Measure accuracy first. Time each pump into a measuring cup, then report the error over repeated 60 mL pours. "
    "This is the instructor's main point: without it the system cannot say how many mL land in the cup.",
    "Flow control per liquid. Milk, cream, syrups and alcohol have different viscosities, so one pump moves them "
    "at different rates. Calibrate flow per liquid, or close the loop with a flow sensor (reported in mL/s).",
    "If weight sensing replaces level sensing, plan for accuracy: calibration with known weights, tare, drift with "
    "temperature and time, vibration while a pump runs, and liquid density (weight to mL differs per liquid).",
    "Applications with tight doses, such as bartending and pharmaceutical dosing (for example antibiotics), raise "
    "the accuracy bar and, for pharma, add traceability and medical-grade materials.",
    "Watertight, food-safe materials, with the electronics separated from the wet side. Choose pumps and "
    "containers for the job: a peristaltic pump keeps the liquid inside the tube and is repeatable at small doses.",
    "Add a servo pinch valve on the outlet so SAFE also closes the line, and a leak sensor under the station.",
    "Fix the duplicate filter with a per-sender sequence window; authenticate the mesh (HMAC + replay window) and "
    "the dashboard (WPA2 + operator login).",
    "Position Mesh Barista as an accessory, not a replacement: adapters for machines people already own (for "
    "example adding milk or cream to the cup a Nespresso or Keurig has just made).",
])

# ====================================================================================== conclusion
heading("Conclusion", 1)
para("Mesh Barista meets the brief's central requirement: no single node, router or cloud service is needed to "
     "keep the system safe. The pump station makes the cross-node decision from the cup node's measurement, "
     "refuses to pour on missing data, and enters a defined safe state on its own when a peer goes silent; any "
     "surviving node's dashboard then names the affected zone. The final build moved the system into a printed "
     "enclosure and replaced the drifting strip sensors with ultrasonic sensors whose readings, when wrong, are "
     "wrong in the safe direction. The most valuable lesson was where safety logic must live: in the node that "
     "owns the actuator, triggered by the absence of messages rather than by a command, because a command is "
     "exactly what a partitioned node cannot receive. A close second was to trust a measurement only after "
     "checking the physical thing it describes. The next concrete step is the one the instructor named: "
     "measure each pump's flow, report pour accuracy, and repair the milk sensor so the system runs NORMAL.")

# ====================================================================================== appendix A
heading("Appendix A — Arduino Code Listing", 1)
para(f"The hardware sketches are listed exactly as in the team repository at commit {COMMIT} (github.com/bash-y/"
     "mesh-barista). The shared headers are identical in all three sketch folders and are listed once. "
     "dashboard_html.h (the gzip-compressed page) is generated by dashboard_src/build_assets.py from "
     "dashboard_src/dashboard.html and is not listed. Mesh credentials are placeholders. A.8 and A.9 are the "
     "Wokwi simulation headers of the 11/12 build.", after=6)
listings = [
    ("A.1  node1_pump_station.ino (Node 1, pump station)", REPO / "node1_pump_station" / "node1_pump_station.ino"),
    ("A.2  node2_control_center.ino (Node 2, control center + gateway)", REPO / "node2_control_center" / "node2_control_center.ino"),
    ("A.3  node3_output.ino (Node 3, output)", REPO / "node3_output" / "node3_output.ino"),
    ("A.4  barista_mesh.h (ESP-NOW mesh, all nodes)", REPO / "dashboard_src" / "barista_mesh.h"),
    ("A.5  barista_web.h (web dashboard server, all nodes)", REPO / "dashboard_src" / "barista_web.h"),
    ("A.6  barista_music.h (buzzer tones, Nodes 1 and 2)", REPO / "dashboard_src" / "barista_music.h"),
    ("A.7  barista_sonar.h (ultrasonic level sensors, Nodes 1 and 3)", REPO / "dashboard_src" / "barista_sonar.h"),
    ("A.8  Wokwi: barista_mesh.h (simulation version with emulated peers, 11/12 build)", VER / "wokwi_barista_mesh.h"),
    ("A.9  Wokwi: barista_web.h (simulation version: Serial dashboard and commands, 11/12 build)", VER / "wokwi_barista_web.h"),
]
for t, path in listings:
    heading(t, 2)
    code(path.read_text().splitlines(), size=7)

# ====================================================================================== appendix B
heading("Appendix B — References", 1)
refs = [
    "Espressif Systems, “ESP32 Series Datasheet,” v4.x. https://www.espressif.com/sites/default/files/documentation/esp32_datasheet_en.pdf",
    "Espressif Systems, “ESP32 Technical Reference Manual” (SAR ADC, LED PWM controller). https://www.espressif.com/sites/default/files/documentation/esp32_technical_reference_manual_en.pdf",
    "Espressif Systems, “ESP-NOW,” ESP-IDF Programming Guide. https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/network/esp_now.html",
    "Espressif Systems, “Watchdogs” (task watchdog timer), ESP-IDF Programming Guide. https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/system/wdts.html",
    "Espressif Systems, Arduino-ESP32 documentation: ADC and LEDC APIs. https://docs.espressif.com/projects/arduino-esp32/en/latest/api/adc.html ; …/api/ledc.html",
    "B. Blanchon, “ArduinoJson 7 documentation.” https://arduinojson.org/v7/",
    "Wokwi, “ESP32 simulation” and part references (wokwi-slide-potentiometer, wokwi-relay-module, wokwi-slide-switch, wokwi-rgb-led). https://docs.wokwi.com/guides/esp32 ; https://docs.wokwi.com/parts/wokwi-relay-module",
    "painlessMesh project documentation (considered, not used). https://gitlab.com/painlessMesh/painlessMesh",
    "Arduino, “Language Reference” (pulseIn, millis). https://www.arduino.cc/reference/en/",
    "Adafruit, “Adafruit_SSD1306” and “Adafruit-GFX-Library.” https://github.com/adafruit/Adafruit_SSD1306",
    f"S. Cadena and D. Critchlow Jr., “Mesh Barista” source repository, commit {COMMIT}, incl. WIRING.md and HANDOFF.md. https://github.com/bash-y/mesh-barista",
    "O. Caglayan, “Project 2: Smart Water Distribution and Pump Control,” ENGR 4399 course brief, Fall 2026.",
    "Vishay, “1N4001 thru 1N4007 General Purpose Plastic Rectifier” datasheet.",
    "Elecfreaks, “Ultrasonic Ranging Module HC-SR04” datasheet.",
]
for i, r in enumerate(refs, 1):
    p = para(f"[{i}]  {r}", size=10, align="left", after=3, indent=0.3)
    p.paragraph_format.first_line_indent = Inches(-0.3)
para("")
para("AI-use disclosure: Anthropic — Claude (Claude Code), used to assist in compiling, formatting and generating "
     "the figures for this report, and in writing parts of the firmware, the Wokwi emulation layer and the test "
     "harness. All engineering content was reviewed by the authors.", size=10, italic=True, align="left")

out = REPO / "docs" / "final" / "Mesh-Barista-Final-Report.docx"
d.save(out)
print("wrote", out, "figures", fig_n[0], "tables", tab_n[0])
