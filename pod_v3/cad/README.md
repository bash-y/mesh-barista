# Mesh Barista v2 prints: Keurig-style, four 12 oz cups

`python cad/make_pod.py` (needs `pip install manifold3d numpy matplotlib`) rebuilds `stl/v2/*.stl` and
`stl/mesh_barista_pod_v2_H2C.3mf` (5 plates for the Bambu H2C). Every size is a parameter at the
top of the script, including the reservoir names (`NAMES`). Measure your cups, pumps and tubing first.

One machine, about 311 wide x 223 deep x 219 mm tall:

```
  +-------------------------------------+
  |  ( 1 )        ( 2 )        ( 3 )    |   back compartment: 3 reservoir cups, pump inside each
  |=====================================|   thin divider wall (full height behind the head)
           |   [ head ]    |                head over the serving cup
           |    ( S )      |                front bay: serving cup slides in from the front
           +---------------+
```

Tubes leave each reservoir through the top of its lid, go over the divider and drop into the head.
Pump wires and sensor cables go down two ports at the back of the compartment into the base.

| Part | Qty | What it does |
|---|---|---|
| base | 1 | T-shaped box under everything: Node 1 + Node 3 boards, DC jack, USB slots. The deck presses into a recess on top and clicks in. |
| deck | 1 | Clicks into the base (snap bead all round; finger notch at the front to pop it out). Reservoir sleeves (a big 1/2/3 inside each), serving-cup stop, 2 cable ports, and 7 hooks the walls click onto. |
| walls | 1 | The thin divider plus the compartment's side and back walls. Push down onto the deck until the hooks click into the windows. Dovetail rail and gussets for the head. |
| head | 1 | Slides down the dovetail rail onto the gussets and clicks on a small bump. Ultrasonic sensor 4, 3 nozzle sleeves, OLED, RGB LED. |
| head_lid | 1 | Presses in and clicks (snap bead). Three inlets labeled 1 2 3 with a legend; each tube drops straight through and its end is the drip tip. |
| lid_1_coffee, lid_2_milk, lid_3_cream | 1 each | Plugs into the reservoir cup. Sensor 1/2/3, fill funnel hole, tube + wire pass-through, vent. Name on the back tab, readable from the front. |
| funnel_1/2/3 | 1 each | Labeled fill funnel; refill without taking the lid off. |
| cap | 3 | Hood over each lid sensor; its two end clips go through slots in the lid and click under it. |
| console, console_plate | 1 each | Node 2 box (joystick + OLED). The plate's four hooks click into the box walls; the joystick board presses onto pegs. |

Every part prints without supports in the orientation it is saved in (lids, caps and the head lid print
top face down; funnels print wide end down). Labels are engraved 0.8 mm deep.

**No screws anywhere.** Everything snaps or slides together. If a snap is too tight or too loose on your
printer, change `SNAP_GAP` (press fits) or the `HOOK` sizes at the top of the script. PETG flexes better
than PLA for the hooks.

## Fit notes from the first print

- **Sensor cap (lids):** the first cap sat 3 mm short and its clips never caught. The cap is now 64 x 26 x 19 mm
  with a 9 mm cable slot, so the header pins clear it and the clips catch the slots in the lids as already printed.
  Reprint only the 3 caps; the lids are unchanged.
- **Head sensor plugs:** with the header facing the nozzle sleeves, straight Dupont plugs touch the middle sleeve
  (about 9.5 mm of room). Turn the HC-SR04 180 degrees in its holes so the header faces the front wall
  (about 14.7 mm of room), or use 90-degree Dupont plugs.
