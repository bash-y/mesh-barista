"""Regenerates the final report's drawn figures: the two Graphviz figures (from the .dot files), the block
diagram and the hardware wiring (pin tables from WIRING.md and the sketches, copied into HW below). The other
PNGs here (Wokwi circuit, relay sequence, fault timeline, hysteresis, dashboard screenshots) were produced for the
11/12 report from the Wokwi project and simulation runs, and are kept as captured. Run: python make_figures.py"""
import csv, json, subprocess
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, FancyArrowPatch

HERE = Path(__file__).resolve().parent
plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
    "font.size": 9, "axes.titlesize": 9, "axes.labelsize": 9, "legend.fontsize": 8,
    "xtick.labelsize": 8, "ytick.labelsize": 8, "axes.grid": True, "grid.linestyle": ":",
    "grid.linewidth": 0.5, "axes.linewidth": 0.7, "savefig.dpi": 250, "mathtext.fontset": "stix",
})


def graphviz():
    for n in ["fig2_node1_fsm", "fig3_pour_flow"]:
        subprocess.run(["dot", "-Tpng", "-Gdpi=250", f"{n}.dot", "-o", f"{n}.png"], cwd=HERE, check=True)


def box(ax, x, y, w, h, text, lw=0.9, fs=7.6, dashed=False, bold=False, fc="white"):
    ax.add_patch(Rectangle((x, y), w, h, fc=fc, ec="k", lw=lw, ls="--" if dashed else "-"))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, weight="bold" if bold else "normal")
    return (x, y, w, h)


def arrow(ax, p, q, text="", style="-", lw=0.9, both=False, rad=0.0, fs=6.6, tx=None, ty=None, ha="center"):
    a = FancyArrowPatch(p, q, arrowstyle="<|-|>" if both else "-|>", mutation_scale=7, lw=lw, ls=style,
                        color="k", connectionstyle=f"arc3,rad={rad}", shrinkA=1, shrinkB=1)
    ax.add_patch(a)
    if text:
        ax.text(tx if tx is not None else (p[0] + q[0]) / 2, ty if ty is not None else (p[1] + q[1]) / 2, text,
                ha=ha, va="center", fontsize=fs, bbox=dict(fc="white", ec="none", pad=0.6))


# --------------------------------------------------------------------------- fig1
def block_diagram():
    fig, ax = plt.subplots(figsize=(7.2, 6.0))
    ax.set_xlim(0, 100); ax.set_ylim(0, 84.5); ax.axis("off")
    cols = [(1, "Node 1 (spec Node A)\nPump station"), (35, "Node 2 (spec Node C)\nControl center + gateway"),
            (69, "Node 3 (spec Node B)\nOutput / distribution")]
    for x, t in cols:
        ax.add_patch(Rectangle((x, 24), 30, 48, fc="#f4f4f4", ec="k", lw=1.0))
        ax.text(x + 15, 70.6, t, ha="center", va="top", fontsize=8.2, weight="bold")
    # sensors
    box(ax, 3, 55, 26, 7, "3 HC-SR04 ultrasonics above the\nreservoirs: Trig 18/19/23, Echo 32/33/34", fs=7.0)
    box(ax, 37, 55, 26, 7, "Joystick: VRx 32, VRy 35 (ADC1)\nSW 27 (click = pour / ACK)")
    box(ax, 71, 55, 26, 7, "HC-SR04 ultrasonic in the cup lid\nTrig 18, Echo 32; 2nd-shortest of 5", fs=7.0)
    # MCUs
    m1 = box(ax, 3, 38, 26, 13, "ESP32 #1  Pump FSM\nNORMAL / DEGRADED / SAFE\nlock < 10 %, unlock > 20 % for 1 s\ncup stop 90 %, stale 1.5 s\norder queue, watchdog 3 s", lw=1.6)
    m2 = box(ax, 37, 40, 26, 9, "ESP32 #2\nmenu, operator ACK,\nsystem view, alarm", lw=1.6)
    m3 = box(ax, 71, 40, 26, 9, "ESP32 #3\ncup % (108 mm empty, 32 mm full)\n1 Hz; 4 Hz while pouring", lw=1.6)
    # outputs
    box(ax, 3, 26, 12.5, 8, "3 relays (NO)\nGPIO 25/26/27\n10 kΩ pull-down", fs=6.6)
    box(ax, 16.5, 26, 12.5, 8, "Passive buzzer\nGPIO 13\n2.7 kHz alarm", fs=6.6)
    box(ax, 37, 26, 26, 8, "OLED (I²C 21/22), buzzer GPIO 25\nUSB serial dashboard 115200 Bd", fs=7.0)
    box(ax, 71, 26, 26, 8, "OLED (I²C 21/22)\nRGB status LED GPIO 25/26/27", fs=7.0)
    for x in (16, 50, 84):
        arrow(ax, (x, 55), (x, 51.3 if x == 16 else 49.2))
    arrow(ax, (9, 38), (9, 34.2)); arrow(ax, (22.7, 38), (22.7, 34.2)); arrow(ax, (50, 40), (50, 34.2)); arrow(ax, (84, 40), (84, 34.2))
    # mesh
    arrow(ax, (29.2, 46), (36.8, 46), "", style="--", both=True, lw=1.1)
    arrow(ax, (63.2, 46), (70.8, 46), "", style="--", both=True, lw=1.1)
    ax.text(33, 47.6, "ESP-NOW", ha="center", fontsize=6.4); ax.text(67, 47.6, "ESP-NOW", ha="center", fontsize=6.4)
    arrow(ax, (84, 72.5), (16, 72.5), "", style="--", lw=1.5, rad=0.10)
    ax.text(50, 81.6, "cross-node rule: Node 3's cup % → Node 1 stops the pump at 90 %\n(direct, or relayed by Node 2 when Nodes 1 and 3 are out of range)",
            ha="center", va="center", fontsize=6.8, style="italic")
    # dashboard
    box(ax, 33, 14.5, 34, 7, "Phones / laptop on the mesh Wi-Fi → http://barista.io\nevery node is an AP serving / , /data , /cmd , /order", fs=6.8)
    for x in (16, 50, 84):
        arrow(ax, (x if x != 50 else 50, 24), (50 + (x - 50) * 0.35, 21.6), style=":", both=True)
    # physical process
    ax.add_patch(Rectangle((1, 1), 98, 11, fc="white", ec="k", lw=0.8, ls="--"))
    ax.text(50, 11.1, "physical process (dyed water)", ha="center", va="top", fontsize=6.8, style="italic")
    box(ax, 3, 2.5, 20, 6.5, "Reservoirs (source tanks)\ncoffee, milk, cream", fs=6.8)
    box(ax, 33, 2.5, 22, 6.5, "3 submersible pumps, own\nsupply, flyback diodes, COM→NO", fs=6.6)
    box(ax, 77, 2.5, 20, 6.5, "Cup (destination tank)", fs=6.8)
    arrow(ax, (23, 5.7), (33, 5.7), lw=1.6); arrow(ax, (55, 5.7), (77, 5.7), "tubing", lw=1.6)
    arrow(ax, (9, 26), (40, 9.2), "switched supply", rad=0.0, fs=6.0, tx=27, ty=16.5)
    fig.tight_layout(); fig.savefig(HERE / "fig1_block_diagram.png"); plt.close(fig)


# --------------------------------------------------------------------------- wiring helpers
def pin_panel(ax, x0, title, rows, power, width=31):
    """One ESP32 with its signal connections. rows: (part, part pin, GPIO, note). power: text lines."""
    n = len(rows)
    top = 60
    h = 4.3 * n + 4
    ax.add_patch(FancyBboxPatch((x0 + 18, top - h), 9, h, boxstyle="round,pad=0.3", fc="#eeeeee", ec="k", lw=0.9))
    ax.text(x0 + 22.5, top + 1.2, "ESP32", ha="center", va="bottom", fontsize=7.5, weight="bold")
    ax.text(x0 + width / 2, top + 6.5, title, ha="center", va="bottom", fontsize=8, weight="bold")
    for k, (part, pp, gpio, note) in enumerate(rows):
        y = top - 3 - 4.3 * k
        ax.add_patch(Rectangle((x0, y - 1.7), 13.5, 3.4, fc="white", ec="k", lw=0.7))
        ax.text(x0 + 6.75, y, part, ha="center", va="center", fontsize=6.2)
        ax.plot([x0 + 13.5, x0 + 18], [y, y], "k-", lw=0.8)
        ax.plot([x0 + 18], [y], "ko", ms=1.8)
        ax.text(x0 + 13.8, y + 0.6, pp, fontsize=5.4, color="0.3", va="bottom")
        ax.text(x0 + 18.6, y, gpio, fontsize=6.3, va="center")
        ax.text(x0 + 27.6, y, note, fontsize=5.6, va="center", color="0.25")
    ax.text(x0 + width / 2, top - h - 2.2, power, ha="center", va="top", fontsize=5.8, style="italic", color="0.25")


HW = {  # from WIRING.md (team repo), checked against the three sketches' pin constants
    "Node 1: pump station": ([
        ("Relay 1 (coffee)", "IN", "GPIO 25", "act.-HIGH"), ("Relay 2 (milk)", "IN", "GPIO 26", "act.-HIGH"),
        ("Relay 3 (cream)", "IN", "GPIO 27", "act.-HIGH"), ("HC-SR04 coffee", "Trig/Echo", "18 / 32", "ultrasonic"),
        ("HC-SR04 milk", "Trig/Echo", "19 / 33", "ultrasonic"), ("HC-SR04 cream", "Trig/Echo", "23 / 34", "ultrasonic"),
        ("Passive buzzer", "I/O", "GPIO 13", "LEDC tone")],
        "Relays, HC-SR04 Vcc→VIN (5 V); buzzer +→3V3; all GND common.\n10 kΩ GPIO 25/26/27→GND. Pumps: supply+→COM, NO→pump+,\npump−→supply−→ESP32 GND; 1N4007 across each pump."),
    "Node 2: control center (gateway)": ([
        ("Joystick", "VRx", "GPIO 32", "ADC1_CH4"), ("Joystick", "VRy", "GPIO 35", "ADC1_CH7"),
        ("Joystick", "SW", "GPIO 27", "pull-up"), ("OLED SSD1306", "SDA", "GPIO 21", "I²C 0x3C"),
        ("OLED SSD1306", "SCL", "GPIO 22", "I²C"), ("Passive buzzer", "I/O", "GPIO 25", "LEDC tone"),
        ("USB-UART", "TX0/RX0", "USB", "dashboard")],
        "Joystick, OLED, buzzer +→3V3 (joystick '+5V' pin on 3V3);\nall GND common. USB to laptop: 115200 Bd text dashboard."),
    "Node 3: output (distribution)": ([
        ("HC-SR04 cup", "Trig", "GPIO 18", "trigger"), ("HC-SR04 cup", "Echo", "GPIO 32", "echo"), ("OLED SSD1306", "SDA", "GPIO 21", "I²C 0x3C"),
        ("OLED SSD1306", "SCL", "GPIO 22", "I²C"), ("RGB LED (CA)", "R", "GPIO 25", "PWM, LOW=on"),
        ("RGB LED (CA)", "G", "GPIO 26", "PWM, LOW=on"), ("RGB LED (CA)", "B", "GPIO 27", "PWM, LOW=on")],
        "HC-SR04 Vcc→VIN (5 V); OLED +→3V3;\nRGB common anode V→3V3; all GND common."),
}


def hw_wiring():
    fig, ax = plt.subplots(figsize=(7.3, 3.9))
    ax.set_xlim(0, 105); ax.set_ylim(14, 70); ax.axis("off")
    for k, (title, (rows, pw)) in enumerate(HW.items()):
        pin_panel(ax, 1 + k * 35, title, rows, pw)
    fig.tight_layout(); fig.savefig(HERE / "fig4_hw_wiring.png"); plt.close(fig)

if __name__ == "__main__":
    graphviz()
    block_diagram()
    hw_wiring()
