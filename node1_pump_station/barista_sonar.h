// HC-SR04 ultrasonic level sensors (Node 1 reservoirs, Node 3 cup). Shared by both sketches.
//
// Wiring: Vcc 3V3 (or 5V with a 1k/2k divider on Echo: the ESP32 pins are 3.3 V), Trig and Echo on GPIOs.
// Bench calibration (2026-12-07, ideaspark test board, cup with the sensor in its lid): the plain speed of
// sound, 343 m/s = 0.1715 mm per us of echo, matched a ruler to 0.05 in from 2.25 to 3.4 in of water, and the
// sensor still read correctly 17 mm from the surface. Resolution about 3 mm. No other correction needed.
//
// Each sensor keeps its last SONAR_KEEP pings; a reading picks one by rank from the sorted pings, which throws
// away stray echoes. Strays off the walls or lid come back LATE (look emptier) and occasionally EARLY, so each
// sketch picks the rank that errs on its safe side.

#include <algorithm>

const int  SONAR_KEEP       = 5;
const long SONAR_TIMEOUT_US = 6000;   // ~1 m: no echo by then = nothing in range (or the sensor is unplugged)
const unsigned long SONAR_GAP_MS = 30;  // between pings of the same sensor, so the last echo has died out

struct Sonar {
  int trig, echo;
  int mm[SONAR_KEEP];   // distance to the liquid surface per ping, 0 = no echo
  int next;
};

void sonarBegin(Sonar& s) {
  pinMode(s.trig, OUTPUT);
  digitalWrite(s.trig, LOW);
  pinMode(s.echo, INPUT);
  for (int i = 0; i < SONAR_KEEP; i++) s.mm[i] = 0;
  s.next = 0;
}

// One ping. Blocks for the echo, at most SONAR_TIMEOUT_US (6 ms).
void sonarPing(Sonar& s) {
  digitalWrite(s.trig, LOW);  delayMicroseconds(4);
  digitalWrite(s.trig, HIGH); delayMicroseconds(10);
  digitalWrite(s.trig, LOW);
  long us = pulseIn(s.echo, HIGH, SONAR_TIMEOUT_US);
  s.mm[s.next] = (int)(us * 0.1715f + 0.5f);
  s.next = (s.next + 1) % SONAR_KEEP;
}

// Distance in mm: the rank-th shortest of the kept pings that got an echo (0 = shortest).
// Returns 0 when fewer than half the pings got an echo: the caller treats that as its unsafe extreme.
int sonarMm(const Sonar& s, int rank) {
  int v[SONAR_KEEP], n = 0;
  for (int i = 0; i < SONAR_KEEP; i++) if (s.mm[i] > 0) v[n++] = s.mm[i];
  if (n * 2 < SONAR_KEEP) return 0;
  std::sort(v, v + n);
  return v[min(rank, n - 1)];
}

// Fill level in %: emptyMm = distance to the surface at 0 %, fullMm = at 100 % (closer to the sensor).
int sonarPct(int mm, int emptyMm, int fullMm) {
  return constrain((long)(emptyMm - mm) * 100 / (emptyMm - fullMm), 0, 100);
}
