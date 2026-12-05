// ESP-NOW link to the ExerAir core module (ESP32-C6), paired by MAC address (config.h: CORE_MAC).
//
// Both directions use the core's text protocol, the same lines it exchanges with the mobile app
// over BLE: newline-terminated, one or more per ESP-NOW packet.
//   core -> display: P,<cmH2O> (50 Hz, + exhale / - inhale)
//                    ST,<IDLE|CAL|BASE|TRAIN>,<-|E|I|B>,E<cmH2O>,I<cmH2O>,<volts>V,<SENS_OK|SENS_ERR> (1 Hz)
//                    READY,<fw>  TRAIN,<dir>  TGT,<E|I>,<cmH2O>,<deg>  IDLE,<why>  ERR,<what>
//                    BASE,<E|I>,PREP   BASE,<E|I>,GO,<n>,<of>   BASE,<E|I>,SHORT,<peak>
//                    BASE,<E|I>,TRY,<n>,<score>,<peak>   BASE,<E|I>,RESULT,<best>
//   display -> core: HELLO (until linked)  PING (every 400 ms, keeps the link up)
//                    BASE,I | BASE,E      one-breath baseline (Baseline page): valve shut, best of 3
//                                         maximal efforts, each scored by the pressure held for 1 s
//                    TRAIN,I|E,<cmH2O>    BreathYaw starts: valve to the level's target
//                    SET,I|E,<cmH2O>      a new level's target
//                    STOP                 valves open
//                    GAME,<level>,<score>,<seconds>,<peak>,<jumps>   a finished level (the core passes it to the app)
// The core opens the valves by itself if this display goes quiet for 1.5 s during a session it started.
#pragma once
#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>
#include <stdarg.h>
#include "config.h"
#include "app.h"

// one step of the core's one-breath baseline, for the Baseline page
struct CalEvent {
  char kind;           // 'A' accepted (valve shutting), 'G' go, 'S' too short, 'Y' effort scored,
                       // 'R' result, 'X' stopped
  char dir;            // 'E' exhale (MEP) or 'I' inhale (MIP)
  int n, of;           // G / Y: effort n of <of>
  float value;         // S: peak.  Y: score (pressure held for 1 s).  R: the baseline
  float peak;          // Y
  char why[20];        // X: BASE_TIMEOUT, SENSOR, SENSOR_FAULT, STOP, DISPLAY_LOST ...
};

struct CoreLink {
  // ---- latest values from the core
  float pressure = 0;          // cmH2O, + exhale, - inhale
  bool sensorOk = true;
  bool have_state = false;     // an ST line has arrived
  char mode = 'I';             // 'I' idle, 'C' baseline / calibration, 'T' training
  bool dirE = false, dirI = false;
  float mep_setting = 0;       // the core's exhale target, cmH2O
  float mip_setting = 0;       // the core's inhale target, cmH2O (positive)
  uint8_t active_mode = 0;     // 0 none, 1 MEP training, 2 MIP training (what BreathYaw reads)
  float battery_v = 0;
  char fw[8] = "";
  uint32_t lines_ok = 0;

  bool paired = false;         // CORE_MAC set and ESP-NOW running
  uint8_t mac[6] = CORE_MAC;
  uint32_t last_rx_ms = 0, last_tx_ms = 0;
  bool ever_rx = false;

  bool connected(uint32_t now) const { return ever_rx && now - last_rx_ms < CORE_LINK_TIMEOUT_MS; }

  // A session this display started (BASE / TRAIN) was stopped: STOP is repeated until the core
  // reports idle, so a lost packet can't leave a valve closed.
  bool wantIdle = false;
  uint32_t last_stop_ms = 0;
  void stop() {
    send("STOP");
    wantIdle = true;
    last_stop_ms = millis();
  }

  // ---- to the core
  void send(const char* line) {
    if (!paired) return;
    if (!strncmp(line, "BASE", 4) || !strncmp(line, "CAL", 3) || !strncmp(line, "TRAIN", 5) || !strncmp(line, "SET", 3)) wantIdle = false;
    char buf[96];
    int n = snprintf(buf, sizeof buf, "%s\n", line);
    if (n > (int)sizeof buf - 1) n = sizeof buf - 1;
    esp_now_send(mac, (const uint8_t*)buf, n);
    last_tx_ms = millis();
  }
  void sendf(const char* fmt, ...) {
    char buf[80];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(buf, sizeof buf, fmt, ap);
    va_end(ap);
    send(buf);
  }

  // ---- calibration steps waiting for the Baseline page
  CalEvent calq[16];
  uint8_t calHead = 0, calTail = 0;
  void pushCal(const CalEvent& e) {
    uint8_t n = (calTail + 1) & 15;
    if (n == calHead) calHead = (calHead + 1) & 15;   // full: drop the oldest
    calq[calTail] = e;
    calTail = n;
  }
  bool popCal(CalEvent& e) {
    if (calHead == calTail) return false;
    e = calq[calHead];
    calHead = (calHead + 1) & 15;
    return true;
  }
  void clearCal() { calHead = calTail; }

  void updateActive() {
    active_mode = mode != 'T' ? 0 : (dirE && !dirI) ? 1 : (dirI && !dirE) ? 2 : 0;
  }
  void setDir(const char* d) {
    dirE = d[0] == 'E' || d[0] == 'B';
    dirI = d[0] == 'I' || d[0] == 'B';
  }

  // one line from the core, already split at the commas
  void handle(char** t, int n, uint32_t now) {
    last_rx_ms = now;
    ever_rx = true;
    lines_ok++;
    const char* k = t[0];
    CalEvent e = {};
    if (!strcmp(k, "P") && n >= 2) {
      pressure = atof(t[1]);
    } else if (!strcmp(k, "ST") && n >= 7) {
      mode = !strcmp(t[1], "CAL") || !strcmp(t[1], "BASE") ? 'C' : !strcmp(t[1], "TRAIN") ? 'T' : 'I';
      setDir(t[2]);
      mep_setting = atof(t[3] + 1);   // "E35"
      mip_setting = atof(t[4] + 1);   // "I15"
      battery_v = atof(t[5]);
      sensorOk = !strcmp(t[6], "SENS_OK");
      have_state = true;
      updateActive();
    } else if (!strcmp(k, "READY") && n >= 2) {
      strlcpy(fw, t[1], sizeof fw);
    } else if (!strcmp(k, "TRAIN") && n >= 2) {
      mode = 'T';
      setDir(t[1]);
      updateActive();
    } else if (!strcmp(k, "TGT") && n >= 3) {
      if (t[1][0] == 'E') mep_setting = atof(t[2]);
      else mip_setting = atof(t[2]);
    } else if (!strcmp(k, "TARE")) {
      sensorOk = true;
    } else if (!strcmp(k, "IDLE")) {
      mode = 'I';
      dirE = dirI = false;
      updateActive();
      e.kind = 'X';
      strlcpy(e.why, n >= 2 ? t[1] : "STOP", sizeof e.why);
      pushCal(e);
    } else if (!strcmp(k, "ERR") && n >= 2) {
      if (!strcmp(t[1], "SENSOR")) {
        sensorOk = false;
        e.kind = 'X';
        strlcpy(e.why, "SENSOR", sizeof e.why);
        pushCal(e);
      }
    } else if (!strcmp(k, "BASE") && n >= 3) {
      mode = 'C';
      e.dir = t[1][0];
      const char* what = t[2];
      if (!strcmp(what, "PREP")) e.kind = 'A';
      else if (!strcmp(what, "GO") && n >= 5) { e.kind = 'G'; e.n = atoi(t[3]); e.of = atoi(t[4]); }
      else if (!strcmp(what, "SHORT") && n >= 4) { e.kind = 'S'; e.value = atof(t[3]); }
      else if (!strcmp(what, "TRY") && n >= 6) { e.kind = 'Y'; e.n = atoi(t[3]); e.value = atof(t[4]); e.peak = atof(t[5]); }
      else if (!strcmp(what, "RESULT") && n >= 4) {
        e.kind = 'R';
        e.value = atof(t[3]);
        mode = 'I';   // the core is idle again, valves open
        dirE = dirI = false;
        updateActive();
      }
      if (e.kind) pushCal(e);
    } else if (!strcmp(k, "CAL")) {
      mode = 'C';     // the app's step-by-step calibration: nothing to show here
    }
    // BR, BTN, BTNS, LIVE, LINK: not used on the display
  }
};

static CoreLink g_link;

// ESP-NOW hands packets over in the Wi-Fi task; loop() parses them (linkService)
struct LinkLine { char s[72]; };
static QueueHandle_t g_linkQ = nullptr;

static void onCoreRecv(const esp_now_recv_info_t* info, const uint8_t* data, int len) {
  if (memcmp(info->src_addr, g_link.mac, 6) != 0) return;   // only the paired core
  int start = 0;
  for (int k = 0; k <= len; k++) {
    if (k == len || data[k] == '\n') {
      int n = k - start;
      if (n > 0) {
        LinkLine l;
        if (n > (int)sizeof(l.s) - 1) n = sizeof(l.s) - 1;
        memcpy(l.s, data + start, n);
        l.s[n] = 0;
        xQueueSend(g_linkQ, &l, 0);   // full: dropped (the next P line follows 20 ms later)
      }
      start = k + 1;
    }
  }
}

inline void printMac(const char* label, const uint8_t* m) {
  Serial.printf("%s %02X:%02X:%02X:%02X:%02X:%02X\n", label, m[0], m[1], m[2], m[3], m[4], m[5]);
}

inline void linkPrintMacs() {
  uint8_t mine[6];
  esp_wifi_get_mac(WIFI_IF_STA, mine);
  printMac("My MAC (put this in the core's DISPLAY_MAC):", mine);
  printMac("CORE_MAC:", g_link.mac);
  Serial.println(!g_link.paired ? "Core link: off (CORE_MAC not set)"
                 : g_link.connected(millis()) ? "Core link: up" : "Core link: waiting for the core");
}

inline void linkBegin() {
  g_linkQ = xQueueCreate(48, sizeof(LinkLine));
  WiFi.mode(WIFI_STA);   // ESP-NOW only: never joins a network
  WiFi.disconnect();
  esp_wifi_set_channel(ESPNOW_CHANNEL, WIFI_SECOND_CHAN_NONE);

  static const uint8_t zero[6] = {0};
  if (memcmp(g_link.mac, zero, 6) == 0) {
    linkPrintMacs();
    return;
  }
  if (esp_now_init() != ESP_OK) { Serial.println("ESP-NOW init failed: core link off"); return; }
  esp_now_register_recv_cb(onCoreRecv);
  esp_now_peer_info_t peer = {};
  memcpy(peer.peer_addr, g_link.mac, 6);
  peer.channel = 0;   // the current channel (ESPNOW_CHANNEL)
  peer.ifidx = WIFI_IF_STA;
  peer.encrypt = false;
  if (esp_now_add_peer(&peer) != ESP_OK) { Serial.println("ESP-NOW add peer failed: core link off"); return; }
  g_link.paired = true;
  linkPrintMacs();
}

// call every loop
inline void linkService() {
  uint32_t now = millis();
  LinkLine l;
  while (g_linkQ && xQueueReceive(g_linkQ, &l, 0) == pdTRUE) {
    char* t[10];
    int n = 0;
    char* save = nullptr;
    for (char* tok = strtok_r(l.s, ",\r", &save); tok && n < 10; tok = strtok_r(nullptr, ",\r", &save)) t[n++] = tok;
    if (n) g_link.handle(t, n, now);
  }
  // keep-alive: HELLO until the core answers (it replies READY + ST), then PING
  bool up = g_link.connected(now);
  if (g_link.paired && now - g_link.last_tx_ms >= (up ? 400u : 500u)) g_link.send(up ? "PING" : "HELLO");
  if (!up) g_link.pressure = 0;   // no stale pressure once the core is gone
  if (g_link.wantIdle && up) {
    if (g_link.mode == 'I') g_link.wantIdle = false;
    else if (now - g_link.last_stop_ms >= 700) g_link.stop();
  }
  if (g_printMac) { g_printMac = false; linkPrintMacs(); }
}

// the core is streaming right now
inline bool coreLinked() { return g_link.connected(millis()); }
