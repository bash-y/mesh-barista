// Mesh Barista: WOKWI SIMULATION of barista_web.h, for Node 1 (pump station).
//
// On hardware every node serves the dashboard page over its own Wi-Fi access point. Wokwi cannot host
// that page without a paid gateway, so this file keeps the parts Node 1's code uses (event log, status
// store, drink menu) and replaces the page with:
//   - a SERIAL DASHBOARD, printed every 5 s and when the system state changes: each node ALIVE/LOST with
//     time since its last heartbeat, sensor values, pump state, system state, affected zone, mesh paths
//     and a timestamped event log (the same fields as Node 2's USB dashboard and the web page);
//   - SERIAL COMMANDS that do what the page's buttons do. Type "help".
//
// Include it once, from the sketch, after barista_mesh.h.

// provided by each sketch
void handleCmd(const char* cmd, int to, int ing, float ml);  // acts only on the commands meant for this node
void addHeader(JsonDocument& doc);
void handleOrder(JsonDocument& doc);  // Node 1 queues the order; the other nodes leave it empty

// ---------- drink menu and order queue (same as hardware) ----------
const int   DRINKS = 4;
const char* DRINK_NAME[DRINKS]  = {"Black coffee", "Latte", "Coffee & cream", "Glass of milk"};
const int   DRINK_ML[DRINKS][3] = {{60, 0, 0}, {30, 45, 0}, {50, 0, 15}, {0, 60, 0}};  // mL of coffee, milk, cream
const int   ORDER_NAME_MAX = 10;  // characters; keeps the queue message inside one ESP-NOW frame
String webQueue;                  // the latest queue message from Node 1 (raw JSON)
void webQueueStore(const String& raw) { webQueue = raw; }

const char* WEB_HOST = "barista.io";

String        webStatus[4];  // latest status JSON per node, index = node number (this node included)
unsigned long webSeen[4];    // millis() when it arrived, 0 = never

struct WebEvent { unsigned long t; String m; };
const int WEB_LOG_N = 16;
WebEvent  webEvents[WEB_LOG_N];
int       webLogHead = 0;
bool      webDirty = false;   // a new event since the last dashboard

void webLog(const String& msg) {
  webEvents[webLogHead].t = millis();
  webEvents[webLogHead].m = msg;
  webLogHead = (webLogHead + 1) % WEB_LOG_N;
  webDirty = true;
  if (msg.startsWith("SIM:") || msg.startsWith("Node 2:") || msg.startsWith("Node 3:"))  // Node 1 prints its own
    Serial.printf("[%8.1fs] %s\n", millis() / 1000.0, msg.c_str());
}

void webStore(int node, const String& status) {
  if (node < 1 || node > 3) return;
  webStatus[node] = status;
  webSeen[node]   = millis();
}

// =====================================================================================================
//  SERIAL DASHBOARD (simulation only)
// =====================================================================================================
String simAgo(unsigned long t) { return t ? String((millis() - t) / 1000.0, 1) + "s" : String("never"); }

String simAffected() {  // the zone to name, from Node 1's own state (it is the node that acts)
  if (state == SAFE) {
    if (safeWhy.indexOf("Node 3") >= 0) return "OUTPUT zone (Node 3) - " + safeWhy;
    if (safeWhy.indexOf("Node 2") >= 0) return "CONTROL zone (Node 2) - " + safeWhy;
    return "PUMP STATION zone (Node 1) - " + safeWhy;
  }
  if (state == DEGRADED) {
    String z;
    for (int i = 0; i < 3; i++) if (locked[i]) z += String(z.length() ? ", " : "") + ING[i] + " reservoir low";
    if (!node2.alive) z += String(z.length() ? ", " : "") + "CONTROL zone (Node 2) LOST, running from the web dashboard";
    return "PUMP STATION zone (Node 1) - " + z;
  }
  return "-";
}

void simDashboard() {
  unsigned long now = millis();
  Serial.println();
  Serial.printf("================ MESH BARISTA DASHBOARD (Wokwi)  t=%.1fs ================\n", now / 1000.0);
  Serial.printf("SYSTEM: %-8s  AFFECTED ZONE: %s\n", STATE_NAME[state], simAffected().c_str());
  Serial.printf("NODE 1  pump station  ALIVE  (this board)   coffee %3d%%%s  milk %3d%%%s  cream %3d%%%s\n",
                levelPct[0], locked[0] ? " LOCK" : "", levelPct[1], locked[1] ? " LOCK" : "", levelPct[2], locked[2] ? " LOCK" : "");
  Serial.printf("NODE 2  control       %-5s  last hb %-6s  ", node2.alive ? "ALIVE" : "LOST", simAgo(node2.lastSeen).c_str());
  if (node2.alive) Serial.printf("its view: %s  menu %s %d mL\n", sim2.state.c_str(), ING[simMenuIng], simMenuMl);
  else             Serial.println("(no data)");
  Serial.printf("NODE 3  output        %-5s  last hb %-6s  cup %d%%%s  (%.0f mL in the cup)\n",
                node3.alive ? "ALIVE" : "LOST", simAgo(node3.lastSeen).c_str(), cupPct, node3.alive ? "" : " STALE", simCupMl);
  Serial.printf("PUMP: %-6s  relays coffee/milk/cream = %d/%d/%d   VALVE: not fitted (relay NO contact is the shutoff)\n",
                pumping >= 0 ? ING[pumping] : "OFF", digitalRead(RELAY_PIN[0]) == RELAY_ON, digitalRead(RELAY_PIN[1]) == RELAY_ON,
                digitalRead(RELAY_PIN[2]) == RELAY_ON);
  String pouring = simCurName.length() ? simCurName + " - " + DRINK_NAME[simCurDrink] : String("none");
  Serial.printf("ORDERS: %d waiting%s%s   pouring: %s\n", simQLen, simQLen ? ", next: " : "", simQLen ? simQHeadName.c_str() : "",
                pouring.c_str());
  Serial.print("MESH PATHS (as Node 1 hears them):");
  for (int n = 2; n <= 3; n++) {
    if (meshDirect(n))   Serial.printf("  Node %d: direct |", n);
    else if (meshVia(n)) Serial.printf("  Node %d: relayed by Node %d (multi-hop) |", n, meshVia(n));
    else                 Serial.printf("  Node %d: no path |", n);
  }
  Serial.printf("  radio %lu sent, %lu relayed, %lu dropped\n", (unsigned long)meshSent, (unsigned long)meshRelayed,
                (unsigned long)meshDropped);
  Serial.println("EVENTS:");
  for (int i = 0; i < WEB_LOG_N; i++) {
    WebEvent& e = webEvents[(webLogHead + i) % WEB_LOG_N];
    if (e.m.length()) Serial.printf("  %8.1fs  %s\n", e.t / 1000.0, e.m.c_str());
  }
  Serial.println("==========================================================================");
}

// ---------- Serial commands ----------
int simIng(const String& s) {
  for (int i = 0; i < 3; i++) if (s == ING[i]) return i;
  return s.length() == 1 && isDigit(s[0]) ? s.toInt() : -1;
}

int simDrink(const String& s) {
  if (s == "black" || s == "coffee") return 0;
  if (s == "latte") return 1;
  if (s == "cream") return 2;
  if (s == "milk") return 3;
  return s.length() == 1 && isDigit(s[0]) ? s.toInt() : -1;
}

void simOrder(const String& name, int drink) {
  String n = name.substring(0, ORDER_NAME_MAX);
  String k = String(random(100000, 999999));  // the random key that lets Node 1 drop a second copy
  DynamicJsonDocument doc(256);
  if (sim2.on) simHeader(sim2, doc);          // a phone on Node 2's access point: Node 2 broadcasts it
  doc["cmd"] = "order";
  doc["n"]   = n.c_str();
  doc["d"]   = drink;
  doc["k"]   = k.c_str();
  if (sim2.on) simDeliver(sim2, doc);
  else         handleOrder(doc);              // a phone on Node 1's access point: webOrder() runs it there
}

void simHelp() {
  Serial.println(F(
    "\nMESH BARISTA - WOKWI COMMANDS (Serial Monitor, Enter to send)\n"
    "  Circuit: slide pots = coffee/milk/cream reservoir levels (GPIO 32/33/34)\n"
    "           switches  = Node 2 power (GPIO 19), Node 3 power (GPIO 21), Node 3 range (GPIO 22): left = normal\n"
    "           buttons   = Node 2 joystick click (GPIO 23), serve/empty the cup (GPIO 4)\n"
    "  click                  joystick click: ACK in SAFE, else pour the next order, else pour the menu\n"
    "  ack                    operator acknowledge (leave SAFE)\n"
    "  pour <ing> <mL>        ing = coffee|milk|cream, e.g. pour milk 80\n"
    "  menu <ing> <mL>        what a joystick click pours when no order waits\n"
    "  stop | trip            stop the pump | trip SAFE from the dashboard\n"
    "  order <name> <drink>   drink = black|latte|cream|milk, e.g. order Ana latte\n"
    "  next | drop <id>       pour the next order | remove an order\n"
    "  n2 on|off  n3 on|off   power an emulated node (off = its heartbeats stop: timeout -> SAFE)\n"
    "  far on|off             Node 3 out of Node 1's range: its frames arrive only via Node 2\n"
    "  empty | cup <mL>       empty the cup | set the water in the cup\n"
    "  freeze                 stall loop() 5 s to trigger Node 1's task watchdog\n"
    "  dash | help            print the dashboard | this list\n"));
}

void simRun(String line) {
  line.trim();
  if (!line.length()) return;
  Serial.printf("> %s\n", line.c_str());
  int sp = line.indexOf(' ');
  String cmd = sp < 0 ? line : line.substring(0, sp);
  cmd.toLowerCase();
  String rest = sp < 0 ? String("") : line.substring(sp + 1);
  rest.trim();
  int sp2 = rest.indexOf(' ');
  String a1 = sp2 < 0 ? rest : rest.substring(0, sp2);
  String a2 = sp2 < 0 ? String("") : rest.substring(sp2 + 1);
  a2.trim();
  a2.toLowerCase();
  String k1 = a1;   // a1 keeps its case for an order's name; keywords compare in lower case
  k1.toLowerCase();

  if (cmd == "help" || cmd == "?")  simHelp();
  else if (cmd == "dash")           simDashboard();
  else if (cmd == "click")          simClick();
  else if (cmd == "ack")            simCommand("ack", 0, -1, 0);
  else if (cmd == "stop")           simCommand("stop", 0, -1, 0);
  else if (cmd == "trip")           simCommand("trip", 0, -1, 0);
  else if (cmd == "pour")           simCommand("pour", 0, simIng(k1), a2.toFloat());
  else if (cmd == "menu") {
    int i = simIng(k1);
    int ml = a2.toInt();
    if (i < 0 || i > 2 || ml < 10 || ml > 240) { Serial.println("usage: menu coffee|milk|cream <10-240>"); return; }
    simMenuIng = i;
    simMenuMl  = ml;
    Serial.printf("menu: a click pours %s %d mL\n", ING[i], ml);
  }
  else if (cmd == "order") {
    int d = simDrink(a2);
    if (!a1.length() || d < 0 || d >= DRINKS) { Serial.println("usage: order <name> black|latte|cream|milk"); return; }
    simOrder(a1, d);
  }
  else if (cmd == "next")  simCommand("next", 0, simQHeadId, 0);
  else if (cmd == "drop")  simCommand("drop", 0, a1.toInt(), 0);
  else if (cmd == "n2")    simPower(sim2, k1 == "on");
  else if (cmd == "n3")    simPower(sim3, k1 == "on");
  else if (cmd == "far")   simSetFar(k1 == "on");
  else if (cmd == "empty") simEmptyCup();
  else if (cmd == "cup")   { simCupMl = constrain(a1.toFloat(), 0, 240); webLog(String("SIM: cup set to ") + (int)simCupMl + " mL"); }
  else if (cmd == "freeze") simFreeze = true;
  else Serial.println("unknown command - type help");
}

void webBegin() {
  Serial.println("Dashboard: Serial (Wokwi build). On hardware: join the mesh Wi-Fi and open http://barista.io");
  simHelp();
}

void webLoop() {
  static String line;
  static unsigned long lastDash = 0, changedAt = 0;
  static String lastSys;
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') { simRun(line); line = ""; }
    else if (line.length() < 80) line += c;
  }
  unsigned long now = millis();
  String sys = String(STATE_NAME[state]) + safeWhy + (node2.alive ? "2" : "") + (node3.alive ? "3" : "");
  if (sys != lastSys) { lastSys = sys; changedAt = now; }
  // every 5 s, and 300 ms after a change of state or links (the events around it have arrived by then)
  if (now - lastDash >= 5000 || (changedAt && now - changedAt >= 300 && changedAt > lastDash)) {
    lastDash = now;
    simDashboard();
  }
}
