// Mesh Barista: WOKWI SIMULATION of barista_mesh.h, for Node 1 (pump station).
//
// Wokwi cannot run three ESP32s on one ESP-NOW channel, so this file keeps the hardware mesh code that
// runs on Node 1 (receive queue, sequence-number dedupe, one-hop relay, link tracking) and replaces only
// the radio with two EMULATED PEERS running on this same board:
//
//   Node 2 (control center / gateway)  heartbeat every 1 s, its own SYSTEM state, operator commands
//   Node 3 (output)                    heartbeat every 1 s, 4x/s while a pump runs, cup level from a cup
//                                      model that fills while Node 1's relay is closed
//
// Every emulated frame is the same JSON the real node sends and enters Node 1 through meshRecv(), the
// same path as a radio frame, so Node 1's own code decides everything. A peer's relayed copy follows its
// direct copy, as on hardware, so the duplicate filter and the link table are exercised too.
//
// Sim-only inputs (the Node 1 hardware pins 13, 25-27, 32-34 are unchanged):
//   GPIO 19 slide switch  Node 2 power        left = on, right = off (peer timeout -> SAFE)
//   GPIO 21 slide switch  Node 3 power        left = on, right = off (peer timeout -> SAFE)
//   GPIO 22 slide switch  Node 3 range        left = in range, right = out of Node 1's range (relayed by Node 2)
//   GPIO 23 push button   Node 2 joystick click (ACK in SAFE, else pour next order / pour the menu)
//   GPIO  4 push button   serve the cup (empty it)
//   GPIO 16/17/18         Node 3's RGB status LED, mirrored here (common anode, LOW = on)
#include <WiFi.h>

// The sketch provides this; it is called from meshLoop(), never from the radio callback.
void onMeshMessage(const String& raw, JsonDocument& doc, int src, int hop, int via);
void webLog(const String& msg);

const int MESH_CHANNEL = 1;              // all three nodes, and their access points, must match
const int MESH_MAX     = 250;            // ESP-NOW's payload limit
const unsigned long LINK_FORGET_MS = 3000;  // a path not heard for this long is no longer current (matches LOST_MS)

uint32_t meshSeq  = 0;
bool     meshUp   = false;
uint32_t meshSent = 0, meshRelayed = 0, meshDropped = 0, meshTooBig = 0;

struct MeshLink {
  long          lastSeq;     // last sequence number accepted from this node, -1 = nothing yet
  unsigned long directAt;    // when a hop-0 message from it last arrived
  unsigned long viaAt;       // when a relayed one last arrived
  int           via;         // which node relayed it
};
MeshLink meshLink[4];

// Demo aid: pretend a node is out of range by ignoring what it sends first-hand.
bool meshDeaf[4] = {false, false, false, false};

// ---------- receive: on hardware the radio callback; here the emulated peers call it ----------
const int MESH_Q = 16;
char          meshQ[MESH_Q][MESH_MAX + 1];
volatile int  meshQHead = 0, meshQTail = 0;

void meshRecv(const uint8_t* data, int len) {
  if (len <= 0 || len > MESH_MAX) return;
  char self[10];
  int  n = snprintf(self, sizeof self, "{\"node\":%d", NODE_ID);
  if (len > n && !memcmp(data, self, n)) return;
  int next = (meshQHead + 1) % MESH_Q;
  if (next == meshQTail) { meshDropped++; return; }  // queue full: the loop is behind
  memcpy(meshQ[meshQHead], data, len);
  meshQ[meshQHead][len] = 0;
  meshQHead = next;
}

// ---------- send ----------
void simHear1(const String& out);  // the emulated peers hear what Node 1 broadcasts

bool meshSendRaw(const String& out) {
  if (out.length() > MESH_MAX) { meshTooBig++; return false; }  // would be cut off: don't send it
  if (!meshUp) return false;
  meshSent++;
  simHear1(out);  // hardware: esp_now_send(MESH_BCAST, ...)
  return true;
}

// Stamp a message as this node's and broadcast it. Fills in "node" and "seq" if the caller has not.
bool meshSend(JsonDocument& doc) {
  if (doc["node"].isNull()) doc["node"] = NODE_ID;
  if (doc["seq"].isNull())  doc["seq"]  = meshSeq++;
  doc["h"] = 0;  // hop count: 0 straight from the node that made it
  String out;
  serializeJson(doc, out);
  return meshSendRaw(out);
}

// ---------- links, as this node currently hears them ----------
bool meshDirect(int n) { return n >= 1 && n <= 3 && meshLink[n].directAt && millis() - meshLink[n].directAt < LINK_FORGET_MS; }
int  meshVia(int n) {
  if (n < 1 || n > 3 || meshDirect(n)) return 0;
  return (meshLink[n].viaAt && millis() - meshLink[n].viaAt < LINK_FORGET_MS) ? meshLink[n].via : 0;
}

String meshLinksJson() {
  String s = "{";
  for (int n = 1; n <= 3; n++) {
    if (n > 1) s += ",";
    s += "\"";
    s += String(n);
    s += "\":{\"d\":";
    s += meshDirect(n) ? "1" : "0";
    s += ",\"v\":";
    s += String(meshVia(n));
    s += "}";
  }
  return s + "}";
}

// =====================================================================================================
//  EMULATED PEERS (simulation only)
// =====================================================================================================
const int SIM_SW_N2 = 19, SIM_SW_N3 = 21, SIM_SW_FAR = 22, SIM_BTN_CLICK = 23, SIM_BTN_EMPTY = 4;
const int SIM_RGB[3] = {16, 17, 18};
const unsigned long SIM_LOST_MS = 3000;   // Nodes 2 and 3 use the same 3 s timeout as Node 1

// Cup model for Node 3's sensor. 240 mL cup, 11.4 cm tall (about 21 mL per cm). The strips cover 3.4 cm
// to 8.4 cm of water, so the reading is 0 % below about 72 mL and 100 % at about 177 mL (the "full" line).
// Linear in between: the hardware's curve is still being calibrated.
const float SIM_CUP_ML_PER_CM = 240.0 / 11.4;
const float SIM_CUP_LO_CM = 3.4, SIM_CUP_HI_CM = 8.4;

struct SimNode {
  int           id;
  const char*   zone;
  bool          on;
  uint32_t      seq;
  unsigned long bootAt, lastSent, nextBeat;
  unsigned long heard1, heardPeer;    // when it last heard Node 1, and the other emulated node
  String        state, why;           // its own view of the system
};
SimNode sim2 = {2, "control", true, 0, 0, 0, 0, 0, 0, "", ""};
SimNode sim3 = {3, "output",  true, 0, 0, 0, 0, 0, 0, "", ""};
bool  simFar      = false;            // Node 3 out of Node 1's range: only Node 2's relay connects them
float simCupMl    = 0;                // water in the cup
int   simCupPct   = 0;
unsigned long simLastPhys = 0;
bool  simFreeze   = false;            // "freeze" command: stall loop() to show the watchdog reset

// What the emulated nodes last heard from Node 1 (both hear the same broadcasts)
String sim1State = "?", sim1Why = "";
int    sim1Pump = 0, sim1Ord = -1;
int    simQLen = 0, simQHeadId = -1;
String simQHeadName = "", simCurName = "";
int    simCurDrink = 0;
String simLvl = "";
int    simMenuIng = 0, simMenuMl = 60;   // Node 2's joystick menu: what a click pours when no order waits

bool simHearsFar(const SimNode& n) { return n.id == 3 && simFar; }  // Node 3 out of Node 1's range
bool simReach1(const SimNode& n)   { return n.on && !simHearsFar(n); }

// Deliver a frame made by an emulated node to Node 1: first-hand if in range, then the other emulated
// node's relayed copy (hop 1) if that node is on and in range of Node 1. Node 1 keeps the first copy.
void simDeliver(SimNode& from, JsonDocument& doc) {
  if (!from.on) return;
  doc["h"] = 0;
  String out;
  serializeJson(doc, out);
  if (out.length() > MESH_MAX) { meshTooBig++; return; }
  from.lastSent = millis();
  SimNode& other = from.id == 2 ? sim3 : sim2;
  if (other.on) other.heardPeer = millis();
  if (simReach1(from)) meshRecv((const uint8_t*)out.c_str(), out.length());
  if (other.on && simReach1(other)) {
    doc["h"] = 1;
    doc["v"] = other.id;
    out = "";
    serializeJson(doc, out);
    meshRecv((const uint8_t*)out.c_str(), out.length());
  }
}

void simHeader(SimNode& n, JsonDocument& doc) {
  doc["node"] = n.id;
  doc["zone"] = n.zone;
  doc["seq"]  = n.seq++;
  doc["up"]   = millis() - n.bootAt;
}

void simEvent(SimNode& n, const String& msg) {
  if (!n.on) return;
  DynamicJsonDocument doc(256);
  simHeader(n, doc);
  doc["evt"] = msg;
  simDeliver(n, doc);
}

// Node 2 and Node 3 hear every Node 1 broadcast while they are on. Node 3 out of range hears it only
// through Node 2's relay.
void simHear1(const String& out) {
  unsigned long now = millis();
  bool h2 = sim2.on, h3 = sim3.on && (!simFar || sim2.on);
  if (h2) sim2.heard1 = now;
  if (h3) sim3.heard1 = now;
  if (!h2 && !h3) return;
  DynamicJsonDocument doc(1024);
  if (deserializeJson(doc, out)) return;
  if (!doc["state"].isNull()) {
    sim1State = doc["state"].as<const char*>();
    sim1Why   = doc["why"] | "";
    sim1Pump  = doc["pump"] | 0;
    sim1Ord   = doc["ord"] | -1;
  }
  if (!doc["queue"].isNull()) {
    JsonArrayConst q = doc["queue"].as<JsonArrayConst>();
    simQLen      = q.size();
    simQHeadId   = simQLen ? q[0][0].as<int>() : -1;
    simQHeadName = simQLen ? q[0][1].as<const char*>() : "";
    simCurName   = doc["cur"].isNull() ? "" : doc["cur"][1].as<const char*>();
    simCurDrink  = doc["cur"][2] | 0;
  }
}

bool sim2Alive1() { return sim2.on && sim2.heard1 && millis() - sim2.heard1 < SIM_LOST_MS; }
bool sim2Alive3() { return sim2.on && sim3.lastSent && millis() - sim3.lastSent < SIM_LOST_MS; }  // 3 s timeout, like Node 1
bool sim3Alive1() { return sim3.on && sim3.heard1 && millis() - sim3.heard1 < SIM_LOST_MS; }
bool sim3Alive2() { return sim3.on && sim2.lastSent && millis() - sim2.lastSent < SIM_LOST_MS; }

// Node 2's evalSystem() and Node 3's updateView(), from what each of them hears.
void simViews() {
  static bool a21 = false, a23 = false, a31 = false, a32 = false;
  bool b21 = sim2Alive1(), b23 = sim2Alive3(), b31 = sim3Alive1(), b32 = sim3Alive2();
  if (sim2.on && b23 != a23) simEvent(sim2, String("Node 3 (output) ") + (b23 ? "ALIVE" : "LOST"));
  if (sim2.on && b21 != a21) simEvent(sim2, String("Node 1 (pump station) ") + (b21 ? "ALIVE" : "LOST"));
  if (sim3.on && b31 != a31) simEvent(sim3, String("Node 1 (pump station) ") + (b31 ? "ALIVE" : "LOST"));
  if (sim3.on && b32 != a32) simEvent(sim3, String("Node 2 (control) ") + (b32 ? "ALIVE" : "LOST"));
  a21 = b21; a23 = b23; a31 = b31; a32 = b32;

  if (sim2.on) {
    String s, z;
    if (!b21)                         { s = "SAFE"; z = sim2.heard1 ? "pump station (Node 1) LOST" : "waiting for Node 1"; }
    else if (!b23)                    { s = "SAFE"; z = sim3.lastSent ? "output (Node 3) LOST" : "waiting for Node 3"; }
    else if (sim1State == "SAFE")     { s = "SAFE"; z = "pump station: " + sim1Why; }
    else if (sim1State == "DEGRADED") { s = "DEGRADED"; z = "pump station: reservoir low"; }
    else                              { s = "NORMAL"; z = "-"; }
    if (s != sim2.state || z != sim2.why) {
      sim2.state = s;
      sim2.why   = z;
      simEvent(sim2, "SYSTEM " + s + "  zone: " + z);
    }
  }
  if (sim3.on) {
    if (!b31) { sim3.state = "SAFE"; sim3.why = sim3.heard1 ? "Node 1 LOST" : "waiting for Node 1"; }
    else { sim3.state = sim1State; sim3.why = sim1State == "SAFE" ? sim1Why : b32 ? String("") : String("Node 2 LOST"); }
  }
}

void simStatus2() {
  DynamicJsonDocument doc(512);
  simHeader(sim2, doc);
  JsonArray joy = doc.createNestedArray("joy");
  joy.add(1900);
  joy.add(1900);
  doc["sel"]   = simMenuIng;
  doc["ml"]    = simMenuMl;
  doc["state"] = sim2.state;
  JsonArray alive = doc.createNestedArray("alive");
  if (sim2Alive1()) alive.add(1);
  if (sim2Alive3()) alive.add(3);
  simDeliver(sim2, doc);
}

int simCupRaw() { return 138 + simCupPct * 11; }  // shown on the dashboard only; Node 1 uses "cup"

void simStatus3() {
  DynamicJsonDocument doc(512);
  simHeader(sim3, doc);
  doc["cup"]   = simCupPct;
  doc["raw"]   = simCupRaw();
  doc["state"] = sim3.state;
  JsonArray alive = doc.createNestedArray("alive");
  if (sim3Alive1()) alive.add(1);
  if (sim3Alive2()) alive.add(2);
  simDeliver(sim3, doc);
}

// The cup fills while a relay is closed (the physical pump), at the pump's flow rate.
void simPhysics() {
  unsigned long now = millis();
  float dt = (now - simLastPhys) / 1000.0;
  simLastPhys = now;
  if (pumping >= 0) simCupMl += FLOW_ML_PER_S[pumping] * dt;
  float cm  = simCupMl / SIM_CUP_ML_PER_CM;
  float pct = (cm - SIM_CUP_LO_CM) / (SIM_CUP_HI_CM - SIM_CUP_LO_CM) * 100;
  simCupPct = constrain((int)pct, 0, 100);
}

// Node 3's status LED (updateLed() in node3_output.ino), mirrored on GPIO 16/17/18.
void simLed() {
  static int last = -1;
  int r = 0, g = 0, b = 0;
  int pump = sim3Alive1() ? sim1Pump : 0;
  if (!sim3.on)                    { r = g = b = 0; }
  else if (pump == 1)              { r = 255; g = 60; }
  else if (pump == 2)              { r = g = b = 255; }
  else if (pump == 3)              { r = 255; g = 180; }
  else if (sim3.state != "NORMAL") { r = (millis() / 250) % 2 ? 255 : 0; }
  else                             { g = 255; }
  int rgb = r << 16 | g << 8 | b;
  if (rgb == last) return;
  last = rgb;
  analogWrite(SIM_RGB[0], 255 - r);
  analogWrite(SIM_RGB[1], 255 - g);
  analogWrite(SIM_RGB[2], 255 - b);
}

void simPower(SimNode& n, bool on) {
  if (n.on == on) return;
  if (on) {  // a node powering up starts over: new uptime, sequence numbers from 0
    n.on = true;
    n.seq = 0;
    n.bootAt = millis();
    n.heard1 = n.heardPeer = n.lastSent = 0;
    n.state = n.why = "";
    n.nextBeat = millis() + 200;
    webLog(String("SIM: Node ") + n.id + " (" + n.zone + ") powered ON");
    simEvent(n, "boot");
  } else {
    n.on = false;
    webLog(String("SIM: Node ") + n.id + " (" + n.zone + ") powered OFF - its heartbeats stop");
  }
}

void simSetFar(bool far) {
  if (far == simFar) return;
  simFar = far;
  webLog(far ? "SIM: Node 3 moved out of Node 1's range - frames only via Node 2's relay"
             : "SIM: Node 3 back in range of Node 1");
}

// A command as Node 2 sends it over the mesh. Without Node 2 the operator uses the web dashboard, which
// every node also serves: then Node 1 runs it itself, as webCmd() does on hardware.
void handleCmd(const char* cmd, int to, int ing, float ml);
void handleOrder(JsonDocument& doc);
void simCommand(const char* cmd, int to, int ing, float ml) {
  if (sim2.on) {
    DynamicJsonDocument doc(256);
    simHeader(sim2, doc);
    doc["cmd"] = cmd;
    doc["to"]  = to;
    doc["ing"] = ing;
    doc["ml"]  = ml;
    simDeliver(sim2, doc);
  } else {
    webLog(String("SIM: Node 2 is off - \"") + cmd + "\" sent from the web dashboard on Node 1");
    handleCmd(cmd, to, ing, ml);
  }
}

// Node 2's onClick(): the joystick button.
void simClick() {
  if (!sim2.on) { webLog("SIM: click ignored - the joystick is on Node 2, which is off"); return; }
  if (!sim2Alive1()) { simEvent(sim2, "click ignored: Node 1 not connected"); return; }
  if (sim1State == "SAFE") {
    simEvent(sim2, "operator ACK sent");
    simCommand("ack", 0, -1, 0);
  } else if (sim1Ord >= 0) {
    simEvent(sim2, "click ignored: an order is pouring");
  } else if (simQLen > 0) {
    simEvent(sim2, String("pour next order: #") + simQHeadId + " " + simQHeadName);
    simCommand("next", 0, simQHeadId, 0);
  } else {
    simEvent(sim2, String("pour requested: ") + ING[simMenuIng] + " " + simMenuMl + " mL");
    simCommand("pour", 0, simMenuIng, simMenuMl);
  }
}

void simEmptyCup() {
  simCupMl = 0;
  webLog("SIM: cup served (emptied)");
}

// Inputs: switches act on a change only, so Serial commands can override them until the next flip.
void simInputs() {
  static int lastN2 = -1, lastN3 = -1, lastFar = -1;
  static bool lastClick = HIGH, lastEmpty = HIGH;
  static unsigned long tClick = 0, tEmpty = 0;
  int n2 = digitalRead(SIM_SW_N2), n3 = digitalRead(SIM_SW_N3), far = digitalRead(SIM_SW_FAR);
  if (n2 != lastN2)   { if (lastN2 >= 0) simPower(sim2, n2 == LOW); lastN2 = n2; }
  if (n3 != lastN3)   { if (lastN3 >= 0) simPower(sim3, n3 == LOW); lastN3 = n3; }
  if (far != lastFar) { if (lastFar >= 0) simSetFar(far == HIGH); lastFar = far; }
  bool c = digitalRead(SIM_BTN_CLICK), e = digitalRead(SIM_BTN_EMPTY);
  if (c == LOW && lastClick == HIGH && millis() - tClick > 300) { tClick = millis(); simClick(); }
  if (e == LOW && lastEmpty == HIGH && millis() - tEmpty > 300) { tEmpty = millis(); simEmptyCup(); }
  lastClick = c;
  lastEmpty = e;
}

void simTick() {
  unsigned long now = millis();
  simInputs();
  simPhysics();
  simViews();
  if (sim2.on && now >= sim2.nextBeat) { sim2.nextBeat = now + 1000; simStatus2(); }
  // Node 3 reports 4x/s while it knows a pump runs, so Node 1 never pours on a stale cup level
  bool fast = sim3Alive1() && sim1Pump != 0;
  if (sim3.on && now >= sim3.nextBeat) { sim3.nextBeat = now + (fast ? 250 : 1000); simStatus3(); }
  else if (sim3.on && fast && sim3.nextBeat > now + 250) sim3.nextBeat = now + 250;
  simLed();
  if (simFreeze) {  // stop feeding the watchdog: the chip resets after WATCHDOG_MS and boots into SAFE
    simFreeze = false;
    Serial.println("SIM: loop() frozen for 5 s - the task watchdog should reset Node 1 after 3 s");
    unsigned long t = millis();
    while (millis() - t < 5000) delay(10);
    Serial.println("SIM: still running - this emulator did not reset on the task watchdog");
  }
}

// ---------- the queue, drained once per loop (hardware code from here on) ----------
void meshLoop() {
  simTick();
  while (meshQTail != meshQHead) {
    String raw = meshQ[meshQTail];
    meshQTail = (meshQTail + 1) % MESH_Q;

    DynamicJsonDocument doc(1024);
    if (deserializeJson(doc, raw)) { meshDropped++; continue; }
    int  src = doc["node"] | 0;
    int  hop = doc["h"] | 0;
    int  via = doc["v"] | 0;
    long seq = doc["seq"] | -1;
    if (src < 1 || src > 3 || src == NODE_ID || seq < 0) continue;  // junk, or this node's own echo
    if (hop == 0 && meshDeaf[src]) continue;                        // "out of range" for the demo

    MeshLink& L = meshLink[src];
    if (seq == L.lastSeq) continue;  // already seen it, by the other path
    L.lastSeq = seq;
    if (hop == 0) L.directAt = millis();
    else          { L.viaAt = millis(); L.via = via; }

    if (hop == 0) {  // heard first-hand: pass it on once, so a node out of range still gets it
      doc["h"] = 1;
      doc["v"] = NODE_ID;
      String out;
      serializeJson(doc, out);
      if (out.length() <= MESH_MAX && meshUp) meshRelayed++;  // hardware: meshSendRaw(out)
    }
    onMeshMessage(raw, doc, src, hop, via);
  }
}

void meshBegin(const char* ssid, const char* password) {
  // Hardware: Wi-Fi access point + ESP-NOW on MESH_CHANNEL. Nothing to start in the simulation, and the
  // credentials stay placeholders (they are never printed).
  (void)ssid;
  (void)password;
  pinMode(SIM_SW_N2, INPUT_PULLUP);
  pinMode(SIM_SW_N3, INPUT_PULLUP);
  pinMode(SIM_SW_FAR, INPUT_PULLUP);
  pinMode(SIM_BTN_CLICK, INPUT_PULLUP);
  pinMode(SIM_BTN_EMPTY, INPUT_PULLUP);
  for (int p : SIM_RGB) { pinMode(p, OUTPUT); digitalWrite(p, HIGH); }  // common anode: HIGH = off
  meshUp = true;
  for (int n = 0; n < 4; n++) meshLink[n] = {-1, 0, 0, 0};
  sim2.on = digitalRead(SIM_SW_N2) == LOW;
  sim3.on = digitalRead(SIM_SW_N3) == LOW;
  simFar  = digitalRead(SIM_SW_FAR) == HIGH;
  sim2.bootAt = sim3.bootAt = simLastPhys = millis();
  sim2.nextBeat = millis() + 300;
  sim3.nextBeat = millis() + 600;
  randomSeed(analogRead(36));
  Serial.printf("SIM: ESP-NOW replaced by emulated peers. Node 2 %s, Node 3 %s, Node 3 %s\n",
                sim2.on ? "on" : "OFF", sim3.on ? "on" : "OFF", simFar ? "OUT OF RANGE of Node 1" : "in range");
}
