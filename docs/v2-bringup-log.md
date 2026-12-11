# v2.0 Rev A — bring-up log

Results against [`docs/v2-test-procedure.md`](v2-test-procedure.md). One section per card.
The unit identity (module MAC) goes on the local sheet only, never in this repo (procedure
step 5.3); cards are named here by their printed board serial.

Probe-point images for the unpowered checks, the first power-up and the loopback jumpers are in
[`docs/bringup/`](bringup/). They are reusable for the other cards.

## Delivery (2026-12-11)

- 5 cards from the JLC order of 2026-11-23, still in the panel with rails.
- Serials printed by JLC as specified: `V2A0001` … in the 2 × 10 mm field on the back,
  plus a Data Matrix and `0001` … on the panel rail.
- J3 (Qwiic) not fitted, as ordered (DNP). Its bare pads are usable as probe points:
  pad 1 = GND, pad 2 = `+3V3` (top side, leftmost two of the four small pads).

## V2A0004 — 2026-12-11

Equipment: handheld DMM (see "Measurement notes"), dev carrier v1.0, PC = Linux host.
No bench supply or scope yet: sections 3.2–3.3, 4, 8.1d/e are still open.

### 1–2. Visual and unpowered checks

The visual check (section 1) was done on the panel. JLC's final DFM had already confirmed every
polarized part (`docs/review-findings.md`, 2026-11-25).

| # | Check | Measured | Result |
|---|---|---|---|
| 2.1 | VCC finger (74) ↔ GND (C14 pad 2) | 149 kΩ | PASS (≈ 152 kΩ) |
| 2.2 | J3 pad 2 (`+3V3`) ↔ pad 1 (GND) | 20k range: rises to over-range | PASS (see note 1) |
| 2.3 | VCC finger (74) ↔ `+3V3` (C3 pad 1) | over-range | PASS |
| 2.4 | CONFIG_0 (21), CONFIG_1 (69) ↔ GND | ≈ 0 Ω both | PASS |
| 2.5 | CONFIG_2 (75) ↔ `+3V3` | 0.999 MΩ | PASS |
| 2.5 | CONFIG_3 (1) ↔ `+3V3` | 1.8–1.9 MΩ (also on a 2nd card) → split: finger 1 ↔ R23 pad 2 = 0.2 Ω, R23 in circuit = 0.995 MΩ | PASS (see note 2) |
| 2.6 | W_DISABLE2# (26) ↔ `+3V3` (C4 pad 1) | 99.6 kΩ | PASS |
| 2.7 | LED_1# (10), WAKE# (23) ↔ GND | over-range both | PASS |
| 2.8 | 12 EXP fingers ↔ GND | over-range all | PASS |
| 2.9 | adjacent EXP fingers | not measured: covered by the 8.2 loopback (no cross-shorts) | covered |

### 3. First power (USB via the dev carrier, JP1 = REG)

The bench-supply steps 3.1–3.3 (dVdt ramp, inrush) are not done yet.

| # | Check | Measured | Result |
|---|---|---|---|
| 3.4 | carrier PWR + CARD LEDs, card D3 green | all on | PASS |
| 3.4 | card `+3V3` (J3 pad 2) | 3.58 V on the DMM ≈ **3.26 V** corrected | PASS (see note 3) |
| — | card input `+3V3_CARD` (carrier J5 hdr 3) | 3.59 V on the DMM ≈ 3.28 V corrected | — |

### 5. USB

| # | Check | Result |
|---|---|---|
| 5.1 | blank flash: enumerates as `303a:1001` USB JTAG/serial | PASS. The ROM resets every 2–3 s (`invalid header: 0xffffffff`), so the port comes and goes: expected with empty flash |
| 5.2 | `esptool flash-id` | PASS: ESP32-S3 (QFN56) **rev v0.2**, embedded PSRAM 2 MB (AP_3v3), flash 8 MB quad (GigaDevice `c8`/`4017`), flash voltage 3.3 V by eFuse |
| 5.3 | MAC | recorded on the local sheet |
| 5.4 | USB-C flipped | not done yet |

### 6. MicroPython

| # | Check | Result |
|---|---|---|
| 6.1 | stock `ESP32_GENERIC_S3` v1.29.0 (2026-08-24 build), erased + written + verified | PASS: enumerates as `303a:4001`, stable; heap 2.06 MB (PSRAM OK) |
| 6.2 | bus held off by hardware only (stock MicroPython idle, JP2/JP3 on GND) | PASS: EXP_0 (carrier J3 hdr 1) 0.06 V on the DMM (see note 4) |
| 6.3 | `boot.py` + `v2_selftest.py` copied, reset | PASS: IO38 = 1 after boot |

### 8. Dev carrier signature (JP2/JP3 = GND)

| # | Check | Result |
|---|---|---|
| 8.1a | idle, `boot.py` holds IO38 high | PASS (0.06 V) |
| 8.1b | `bus_on()` | PASS: EXP_0 3.67 V on the DMM ≈ 3.3 V corrected |
| 8.1c | bus held off again | PASS (IO38 = 1) |
| 8.1d/e | on/off timing (scope) | open |
| 8.2a | `main(signature=True, loopback=True, loop01=True)`, 6 vertical jumpers on carrier J3 | **PASS**: see the report below |

Self-test report (script 0.2):

```
[PASS ] chip                   micropython 1.29.0, cpu 160 MHz, die 26 C
[PASS ] flash size             8 MB (N8R2)
[PASS ] PSRAM                  heap 2012 kB, 1 MB strided r/w errors 0
[PASS ] J3/J4 pull sweep       IO8-14, IO21, IO43/44
[CHECK] status LED D4          -> operator: red D4 blinked 5x, green D3 on      OK
[CHECK] W_DISABLE2# -> IO40    -> JP5 on: IO40 = 1, JP5 off: IO40 = 0           OK
[CHECK] LED_1# pin 10          -> operator: carrier D5 blinked 5x               OK
[CHECK] WAKE_ON_WWAN# pin 23   -> operator: carrier D6 (JP6) 3 short + 1 long   OK
[PASS ] B released (IO38=0)    EXP_0<->EXP_1 conducts, loopback 5/5 pairs conduct
[PASS ] loopback EXP_2..11     10 lines, both directions, no cross-shorts
[PASS ] loopback EXP_0/1       open-drain, both directions
[PASS ] A hold-off (IO38=1)    loopback 0/5 pairs conduct -> bus off
[PASS ] C re-hold (IO38=1)     loopback 0/5 pairs conduct -> bus off
[PASS ] WiFi scan              6 APs, strongest -56 dBm
[SKIP ] Qwiic I2C (J3)         J3 not fitted
SUMMARY  PASS 10  FAIL 0  SKIP 1  CHECK 4 (all 4 confirmed by the operator)
```

### Open for V2A0004

- With a bench supply and scope: 3.1–3.3 (dVdt ramp, inrush), **4 (OVLO trip/release, 5 V
  survival)**, 8.1d/e (bus timing). Use a calibrated DMM for section 4 (note 3).
- Without a scope: 5.4, 7.1 (signature corner cases), 7.2/7.3 (EXP leakage, needs a µA range),
  8.3 (EEPROM, reworked carrier), 8.5, 9 (host sidebands).
- Hand-solder J3, then re-run the self-test for the Qwiic item.

### Measurement notes

1. **2.2 on the 2k range** read 0.355 kΩ: a snapshot of the module's rail capacitance charging
   at the higher test current. On the 20k range the reading climbs to over-range. Use 20k or
   higher for 2.2.
2. **2.5 CONFIG_3 (pin 1)** read 1.8–1.9 MΩ to `+3V3` on two cards, while CONFIG_2 (identical
   network) read 0.999 MΩ. The split measurement shows the circuit is correct (finger ↔ R23
   0.2 Ω, R23 0.995 MΩ), so the high reading most likely came from the hand measurement at the
   outermost finger. Not a card or design issue.
3. **The DMM reads about +10 % high on DC volts.** Against earlier references on the same
   carrier: `+1V8_REF` 1.97 V (was 1.78 V), `+3V3_CARD` 3.59 V (was 3.28 V), `+5V` 5.5 V (was
   5.15 V, USB). Corrected, the card rail is ≈ 3.26 V; this is also why the OVLO (3.44–3.57 V)
   did not trip at an apparent 3.58 V. Replace or verify the meter before section 4, which needs
   absolute accuracy on 10 mV steps.
4. **Bus indicator without a 100 kΩ:** the DMM's own ~10 MΩ input works as the load on EXP_0.
   Bus off reads a few tens of mV (here 0.06 V on the DMM), bus on reads the 3.3 V pull-up.
   Any 10 kΩ–1 MΩ resistor also works (bus on = 2.2–3.3 V).

## Cards V2A0001–V2A0003, V2A0005 — 2026-12-11 (test station)

Tested with `tools/v2_station.py` (stage-1 automation, `v2/firmware/README.md` §0) on the dev
carrier: JP1 = REG, JP2/JP3 = GND, JP4 and JP6 fitted, 6 J3 loopback jumpers. Each card went
from blank flash to a full self-test in one command (44–47 s). The unpowered resistance checks
(section 2) were not repeated on these four; the station's power-up and self-test cover shorts
functionally.

| Card | Chip | Flash / PSRAM | Self-test | LEDs (operator) |
|---|---|---|---|---|
| V2A0001 | ESP32-S3 QFN56 rev v0.2 | 8 MB / 2 MB | PASS 10, FAIL 0 | OK |
| V2A0002 | ESP32-S3 QFN56 rev v0.2 | 8 MB / 2 MB | PASS 10, FAIL 0 | OK |
| V2A0003 | ESP32-S3 QFN56 rev v0.2 | 8 MB / 2 MB | PASS 10, FAIL 0 | OK |
| V2A0004 | ESP32-S3 QFN56 rev v0.2 | 8 MB / 2 MB | PASS 10, FAIL 0 (by hand, then station re-test) | OK |
| V2A0005 | ESP32-S3 QFN56 rev v0.2 | 8 MB / 2 MB | PASS 10, FAIL 0 | OK |

**5 / 5 cards pass, no assembly defect.** MACs are in the station's unit record, not here.

Observations:
- **Green D3 too bright** (owner: "kills my eyes"). R3 = 100 Ω was chosen because v1's 330 Ω
  was visibly dim (`hardware/blocks/leds/leds.py`). Next revision: about 220 Ω. Try it by hand
  on one card first (swap R3) before changing the BOM.
- The side-view LEDs are hard to see from above with the card in the carrier: look at the
  card's long edge on the EXP-header side, from a low angle.
- `machine.bootloader()` from stock MicroPython leaves the card silent (CPU-only reset while
  TinyUSB owns the USB PHY) until RESET. Reflashing a card that already runs MicroPython needs
  BOOT+RESET; the station asks for it.
