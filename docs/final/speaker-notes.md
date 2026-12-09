# Mesh Barista final presentation: speaker notes

## 1. cover

Mesh Barista is our Project 2 smart water distribution system in a coffee costume: three reservoirs are the source tanks, the cup is the destination tank, and dyed water stands in for coffee, milk and cream. The point is not the drink; it is a pump system that stays safe when nodes and links fail.

## 2. problem

Each of the four failure modes maps to a rule in the firmware, which we show on the safety slide.

## 3. architecture

Three ESP32s, one per zone. They talk over ESP-NOW broadcast with a one-hop relay, so if Node 1 and Node 3 cannot hear each other, Node 2 carries the cup reading. Every node is also a Wi-Fi access point with the same name, serving the same dashboard, so the page survives any one node going off. The amber loop is the one cross-node rule: the cup sensor stops the pump.

## 4. hardware

Signal parts run on 3V3; only the relays and the HC-SR04s take 5V from VIN. Pumps never draw from the ESP32: each relay's COM and NO switch the pump supply, with a flyback diode across each pump. Stray echoes are handled by taking 5 pings and picking by rank: the cup errs fuller, the reservoirs err emptier, so a bad reading always stops early rather than overflowing or running dry.

## 5. enclosure

Front view: the serving cup slides into the front bay under the head, which holds the cup sensor, the nozzles and the OLED. Back view: the three reservoir cups, each with a labelled lid, a fill funnel and a sensor cap, and a tube that rises over the divider into the head. The base holds Nodes 1 and 3. The deck clicks into the base, the walls click onto hooks in the deck, and the head slides down a dovetail rail. The first print of the walls failed at the overhang under the head, so we flipped it and printed a separate head-mount patch that clips into the existing snap windows. The cups we bought were wider than the CAD, so small printed collars and lid adapters make them sit right without reprinting the deck.

## 6. implementation

The relay is ours: a few dozen lines on top of ESP-NOW, with sequence numbers to drop repeats. The dashboard is one gzipped HTML file compiled into every sketch. It polls once a second and, when the node it came from stops answering, carries on from another node. Orders carry a random key so a relayed duplicate is dropped.

## 7. safety

Node 1 owns the pumps, so it enforces every rule itself: it does not wait to be told to stop. A missing sensor echo also errs safe: the cup reads full and a reservoir reads empty. SAFE never clears on its own, because a pour that stopped halfway leaves the cup in a state only a person can judge.

## 8. demo

Live: scan the Wi-Fi code, then the barista.io code, enter a name and order. The operator pours each order with a joystick click. Then pull Node 3's power during a pour: the pump stops within 1.5 s and the system goes SAFE at 3 s. If the hardware misbehaves, switch to the simulated demo, which runs the same page against the same rules; its Do it button drives each step.

## 9. results

Status as of December 8: the machine is printed and assembled, all four level sensors are calibrated, and the cup-full stop and the empty-reservoir lock were tested on the hardware. Still open: each pump’s flow rate, so pours are timed at the 20 mL/s default; a dry run of the order queue from two or three phones; and the cream pump’s electrical noise. Once a pump is timed into a measuring cup, replace the 20 mL/s estimate with the measured rate.

## 10. lessons

The common thread: check the physical thing, not the signal that says it happened. A relay click, a sensor count and a CAD dimension all looked right and were not.

## 11. next

The operator view is hidden from guests but not protected: /cmd still accepts any command, which is why a login is on the list.

