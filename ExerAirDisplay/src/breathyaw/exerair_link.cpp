#include "exerair_link.h"
#include <string.h>

namespace {
enum { T_SENSOR = 0x01, T_STATE = 0x02, T_EVENT = 0x03, T_HELLO = 0x04, T_HELLO_ACK = 0x81, T_COMMAND = 0x82,
       T_GAME_RESULT = 0x83 };
inline int16_t rd16(const uint8_t* p) { return (int16_t)(p[0] | (p[1] << 8)); }
inline void wr16(uint8_t* p, uint16_t v) { p[0] = v & 0xFF; p[1] = v >> 8; }
}  // namespace

uint16_t ExerAirLink::crc16(const uint8_t* data, int n, uint16_t crc) {
    for (int i = 0; i < n; i++) {
        crc ^= (uint16_t)data[i] << 8;
        for (int b = 0; b < 8; b++) crc = (crc & 0x8000) ? (uint16_t)((crc << 1) ^ 0x1021) : (uint16_t)(crc << 1);
    }
    return crc;
}

int ExerAirLink::build(uint8_t* out, uint8_t type, uint8_t seq, const uint8_t* payload, uint8_t len) {
    out[0] = 0xAA;
    out[1] = 0x55;
    out[2] = type;
    out[3] = len;
    out[4] = seq;
    if (len) memcpy(out + 5, payload, len);
    wr16(out + 5 + len, crc16(out + 2, 3 + len));
    return 7 + len;
}

void ExerAirLink::queue(uint8_t type, const uint8_t* payload, uint8_t len) {
    if (tx_len_ + 7 + len > (int)sizeof(tx_)) return;  // TX backlog full: drop
    tx_len_ += build(tx_ + tx_len_, type, tx_seq_++, payload, len);
}

int ExerAirLink::take_tx(uint8_t* out, int max) {
    int n = tx_len_ < max ? tx_len_ : max;
    memcpy(out, tx_, n);
    memmove(tx_, tx_ + n, tx_len_ - n);
    tx_len_ -= n;
    return n;
}

void ExerAirLink::send_command(uint8_t cmd, int16_t value) {
    uint8_t p[3] = {cmd, 0, 0};
    wr16(p + 1, (uint16_t)value);
    queue(T_COMMAND, p, 3);
}

void ExerAirLink::send_game_result(uint8_t game_id, uint16_t score, uint16_t duration_s, int16_t peak_pressure_x10,
                                   uint8_t breaths) {
    uint8_t p[8];
    p[0] = game_id;
    wr16(p + 1, score);
    wr16(p + 3, duration_s);
    wr16(p + 5, (uint16_t)peak_pressure_x10);
    p[7] = breaths;
    queue(T_GAME_RESULT, p, 8);
}

bool ExerAirLink::connected(uint32_t now_ms) const {
    return ever_rx_ && (uint32_t)(now_ms - last_rx_ms_) < EXERAIR_LINK_TIMEOUT_MS;
}

void ExerAirLink::update(uint32_t now_ms) {
    // The core only streams after HELLO_ACK. If nothing is arriving (for example the
    // display booted after the core's HELLO), offer an ACK once a second.
    if (!connected(now_ms) && (uint32_t)(now_ms - last_ack_ms_) >= 1000) {
        last_ack_ms_ = now_ms;
        uint8_t p[3] = {EXERAIR_PROTOCOL_VERSION, 0, 0};
        wr16(p + 1, EXERAIR_DISPLAY_FW);
        queue(T_HELLO_ACK, p, 3);
    }
}

void ExerAirLink::handle(uint8_t type, const uint8_t* p, uint8_t len, uint32_t now_ms) {
    last_rx_ms_ = now_ms;
    ever_rx_ = true;
    frames_ok++;
    if (type == T_SENSOR && len >= 8) {
        pressure = rd16(p + 4) * 0.1f;
        breath_phase = p[6];
        sensor_status = p[7];
    } else if (type == T_STATE && len >= 12) {
        mep_setting = rd16(p + 0) * 0.1f;
        mip_setting = rd16(p + 3) * 0.1f;
        if (mep_setting < 0) mep_setting = -mep_setting;
        if (mip_setting < 0) mip_setting = -mip_setting;
        active_mode = p[6];
        battery_mv = (uint16_t)rd16(p + 8);
        battery_pct = p[10];
        flags = p[11];
        have_state = true;
    } else if (type == T_HELLO && len >= 1) {
        version_mismatch = p[0] != EXERAIR_PROTOCOL_VERSION;
        uint8_t a[3] = {EXERAIR_PROTOCOL_VERSION, 0, 0};
        wr16(a + 1, EXERAIR_DISPLAY_FW);
        queue(T_HELLO_ACK, a, 3);
        last_ack_ms_ = now_ms;
    }
}

void ExerAirLink::feed(const uint8_t* data, int n, uint32_t now_ms) {
    for (int i = 0; i < n; i++) {
        uint8_t b = data[i];
        switch (rx_state_) {
            case 0: if (b == 0xAA) rx_state_ = 1; break;
            case 1: rx_state_ = (b == 0x55) ? 2 : (b == 0xAA ? 1 : 0); break;
            case 2: rx_type_ = b; rx_state_ = 3; break;
            case 3:
                rx_len_ = b;
                if (rx_len_ > 32) { frames_bad++; rx_state_ = 0; } else rx_state_ = 4;
                break;
            case 4:
                rx_seq_ = b;
                rx_pos_ = 0;
                rx_state_ = rx_len_ ? 5 : 6;
                break;
            case 5:
                rx_[rx_pos_++] = b;
                if (rx_pos_ >= rx_len_) rx_state_ = 6;
                break;
            case 6: rx_crc_ = b; rx_state_ = 7; break;
            case 7: {
                rx_crc_ |= (uint16_t)b << 8;
                uint8_t head[3] = {rx_type_, rx_len_, rx_seq_};
                uint16_t c = crc16(rx_, rx_len_, crc16(head, 3));
                if (c == rx_crc_) handle(rx_type_, rx_, rx_len_, now_ms);
                else frames_bad++;
                rx_state_ = 0;
                break;
            }
        }
    }
}
