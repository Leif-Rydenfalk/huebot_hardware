// microduck-bus-servo -- MCU half. Signed: foreman/microduck-assembly, 2026-10-02.
// Raw packet pass-through to the HD-1910 TTL bus on D0/D1 (Serial1) via the URT-2.
// The sketch knows no servo protocol: the Mac builds packets (bus.py) and reads replies,
// so the register map lives in one place and is checked against real replies.
#include <Arduino_RouterBridge.h>
#include <vector>
#include <zephyr/kernel.h>

K_MUTEX_DEFINE(bus_mtx);
static uint8_t g_rx[64];
static int g_rxn = 0;
static int g_baud = 0;

int bus_begin(int baud) {
  k_mutex_lock(&bus_mtx, K_FOREVER);
  if (g_baud) Serial1.end();
  Serial1.begin((unsigned long)baud);
  g_baud = baud;
  k_mutex_unlock(&bus_mtx);
  return 1;
}

// Sends tx, collects everything that comes back within wait_ms (echo included). Returns byte count.
int bus_send(std::vector<uint8_t> tx, int wait_ms) {
  if (!g_baud) return -1;
  if (wait_ms < 1) wait_ms = 1; if (wait_ms > 200) wait_ms = 200;
  k_mutex_lock(&bus_mtx, K_FOREVER);
  while (Serial1.available()) Serial1.read();
  Serial1.write(tx.data(), tx.size());
  Serial1.flush();
  g_rxn = 0;
  uint32_t t0 = millis();
  while ((uint32_t)(millis() - t0) < (uint32_t)wait_ms) {
    while (Serial1.available() && g_rxn < (int)sizeof g_rx) g_rx[g_rxn++] = (uint8_t)Serial1.read();
  }
  int n = g_rxn;
  k_mutex_unlock(&bus_mtx);
  return n;
}

int bus_rx(int i) { return (i >= 0 && i < g_rxn) ? (int)g_rx[i] : -1; }
int bus_baud() { return g_baud; }

void setup() {
  Bridge.begin();
  Bridge.provide("bus_begin", bus_begin);
  Bridge.provide("bus_send", bus_send);
  Bridge.provide("bus_rx", bus_rx);
  Bridge.provide("bus_baud", bus_baud);
}
void loop() {}
