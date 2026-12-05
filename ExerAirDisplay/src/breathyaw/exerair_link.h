// ExerAir core <-> display UART link (115200 8N1).
//
// Frame:  AA 55 | TYPE | LEN | SEQ | PAYLOAD[LEN] | CRC16 (little-endian)
// CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF) over TYPE, LEN, SEQ and PAYLOAD.
//
// Core -> display:  0x01 SENSOR, 0x02 STATE (12-byte revised layout), 0x03 EVENT, 0x04 HELLO
// Display -> core:  0x81 HELLO_ACK, 0x82 COMMAND, 0x83 GAME_RESULT
//
// This class is platform-free: feed it received bytes, call update() regularly,
// and send whatever take_tx() returns.
#pragma once
#include <stdint.h>

#define EXERAIR_PROTOCOL_VERSION 1
#define EXERAIR_DISPLAY_FW 0x0100
#define EXERAIR_GAME_ID_BREATHYAW 1
#define EXERAIR_LINK_TIMEOUT_MS 500

class ExerAirLink {
public:
    // ---- latest values from the core -------------------------------------------
    float pressure = 0;          // cmH2O, + exhale, - inhale (SENSOR)
    uint8_t breath_phase = 0;    // 0 idle, 1 inhale, 2 exhale
    uint8_t sensor_status = 0;   // 0 = valid fresh data
    bool have_state = false;     // a STATE packet has been received
    float mep_setting = 0;       // cmH2O (positive)
    float mip_setting = 0;       // cmH2O (reported negative by the core, stored positive)
    uint8_t active_mode = 0;     // 0 none, 1 MEP training, 2 MIP training
    uint16_t battery_mv = 0;
    uint8_t battery_pct = 0;
    uint8_t flags = 0;
    bool version_mismatch = false;
    uint32_t frames_ok = 0, frames_bad = 0;

    void feed(const uint8_t* data, int n, uint32_t now_ms);
    void update(uint32_t now_ms);                 // call every loop
    bool connected(uint32_t now_ms) const;        // a valid frame arrived in the last 500 ms
    int take_tx(uint8_t* out, int max);           // bytes waiting to be sent to the core
    void send_command(uint8_t cmd, int16_t value);
    void send_game_result(uint8_t game_id, uint16_t score, uint16_t duration_s, int16_t peak_pressure_x10,
                          uint8_t breaths);

    static uint16_t crc16(const uint8_t* data, int n, uint16_t crc = 0xFFFF);
    // Build a frame into out (needs len + 7 bytes). Returns the frame length.
    static int build(uint8_t* out, uint8_t type, uint8_t seq, const uint8_t* payload, uint8_t len);

private:
    void handle(uint8_t type, const uint8_t* p, uint8_t len, uint32_t now_ms);
    void queue(uint8_t type, const uint8_t* payload, uint8_t len);

    uint8_t rx_[40];
    uint8_t rx_state_ = 0, rx_len_ = 0, rx_pos_ = 0, rx_type_ = 0, rx_seq_ = 0;
    uint16_t rx_crc_ = 0;
    uint8_t tx_[96];
    int tx_len_ = 0;
    uint8_t tx_seq_ = 0;
    uint32_t last_rx_ms_ = 0;
    bool ever_rx_ = false;
    uint32_t last_ack_ms_ = 0;
};
