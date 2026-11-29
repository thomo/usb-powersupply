# USB Power Supply

One shared 5 V / 100 W switching supply that powers several Raspberry Pis and USB loads through individually fused, MOSFET-switched branches.

> **Status:** work in progress. The design is not validated yet: check the part datasheets before building, and treat all values as a starting point.

## Goal

Replace a drawer full of USB wall adapters with one supply:

- One 5 V 20 A (100 W) open-frame supply in a closed, PE-bonded enclosure.
- **3 PCBs with 2 branches each = 6 branches**, all on one 5 V rail.
- Every branch has its **own fuse** and a **high-side P-MOSFET** (AO4407A).
- One branch can be **switched from a Raspberry Pi GPIO** (for example to power a USB-A device such as an iPad on a timer).
- Output trimmed to about **5.15 V, measured at the Pi under load**, so a Pi 4 never flags undervoltage.

Planned load mix: 3× Raspberry Pi 4, 1× Raspberry Pi 3, one USB-A port for sensors (max 1 A) and one switched USB-A port for an iPad. Worst case is about 14.6 A (73 W); realistic load is 5-8 A (25-40 % of the supply).

## Repository layout

| Path | Content |
| --- | --- |
| `usb-powersupply.kicad_pro` / `.kicad_sch` / `.kicad_pcb` | KiCad project: dual-output board (2 branches per board) |
| `usb-powersupply.kicad_sym`, `sym-lib-table` | project symbol library (AO4407A) |
| `usb-powersupply.pdf` | schematic as PDF |
| `gerber/` | Gerber and drill files for fabrication |
| `pcb/build_pcb.py` | builds the board from the schematic netlist (KiCad Python) |
| `pcb/*.png`, `pcb/drc.rpt` | board previews and the DRC report |
| `sim/` | ngspice test bench for one channel (turn-on, inrush, supply and fuse sweeps) |
| `docs/` | drawings used in this README |

The KiCad board is the current implementation of the concept below. Its reference designators (e.g. F103 / F203, J102 / J103) differ from the generic R / C numbers in the concept drawings.

## Schematic

Q numbers follow the board numbering (Q1xx = branch 1, Q2xx = branch 2, xx01 = P-MOSFET, xx02 = driver); the R and C numbers are generic.

### Structure

Build **3 PCBs with 2 branches each = 6 branches**, all hanging off one 5 V rail. Every branch has the same blocks: fuse F2, P-MOSFET Q101 / Q201, a gate-control block (driver Q102 / Q202 with R3, R4, R5) and connector pads.

- **Q101 and Q201 (AO4407A) are fitted on all boards**, on every branch.
- **Q202 (2N7002) with R3, R4, R5 is fitted on one board only**, to switch the USB-A port from a Raspberry Pi GPIO. Q102 is not fitted.
- **Where no driver is fitted, tie the gate of Q101 / Q201 to GND** with a solder jumper (or a 0 Ω resistor) and leave R3 out. Without it the gate floats and Q1 may stay off, because R3 pulls the gate to the source.

| Branch type | Count | Used for | Parts |
| --- | --- | --- | --- |
| Pi branch | 4 | 3× Pi 4, 1× Pi 3 | F2 3.15 A, Q1 always on, C2 and C3 at the Pi end, USB-C or micro-USB pigtail |
| Plain USB-A branch | 1 | sensors (max 1 A) | F2 1.6 or 2 A, Q1 always on, USB-A socket |
| Switched USB-A branch | 1 | iPad | F2 3.15 A, Q201 + Q202 with R3 to R5, USB-A socket, optional Apple dividers |

The switched branch sits on one board, as branch 2 (Q201 / Q202) in the drawings.

### Supply and Pi branch

Drawn once; used 4×. The sensors branch is the same without C2 / C3.

![Supply, trunk and a Pi branch with fuse, always-on P-MOSFET and local capacitors](docs/supply-and-pi-branch.svg)

### Switched USB-A branch

Branch 2 of one board: Q201 plus the driver Q202, controlled from a Raspberry Pi GPIO. The USB-A socket powers the iPad; see the next drawing for the optional Apple dividers.

![Switched USB-A branch: fuse, P-MOSFET Q201, driver Q202 and GPIO control](docs/switched-usb-a-branch.svg)

### USB-A socket: optional Apple dividers

Fit these only if the iPad shows "Not Charging" or charges slowly on the plain port. They connect to the switched VBUS, so they are off when Q201 is off. Values are an estimate for the "Apple 2.1 A" signature; check them with the real device.

![Optional Apple 2.1 A resistor dividers on D+ and D- of the USB-A socket](docs/apple-dividers.svg)

### Connections

Shared by all branches:

- AC side: 230 V in, F0 (T2A slow-blow), into the supply L/N, PE bonded to the supply earth terminal. All inside a closed enclosure.
- DC trunk: supply V+ to F1 (15 A) to the +5 V rail. C1 (about 1000 µF) between rail and GND. Supply V- is the common GND.
- Every branch: rail to its own fuse F2, then to Q101 / Q201 source, then from the drain to the connector. GND returns to the supply V- on thick wire.
- Q101 / Q201 in the always-on branches: gate tied to GND by a solder jumper (Vgs of about -5 V, fully on). R3 and the driver are not fitted. Q1 adds about 40 mV of voltage drop at 3 A, which you include when trimming the supply (measure at the Pi).

Pi branch (4×):

- F2 3.15 A (4 A if the Pi powers USB peripherals), then Q1, then USB-C or micro-USB pigtail to the Pi.
- Pi end: C2 (470 µF low-ESR electrolytic or polymer, observe polarity) and C3 (100 nF ceramic) between 5 V and GND, mounted at the plug. They absorb the load steps that the wire resistance would otherwise turn into undervoltage dips. With short, thick cables you can drop C2 to 100 µF.
- Because Q1 is always on, it never switches with C2 behind it, so no soft-start is needed. Power-up inrush is limited by the supply's own ramp.

Plain USB-A branch (sensors): F2 1.6 or 2 A fast, Q1 always on, then a USB-A socket (max 1 A load).

Switched USB-A branch:

- F2 3.15 A to Q201 source. Q201 drain is the switched 5 V to the USB-A socket.
- Q201 gate: R3 (10 k) pulls the gate to Q201's source, which turns Q201 off. When Q202 is on, it pulls the gate to GND, which turns Q201 on (Vgs of about -5 V). The gate jumper is open on this branch.
- Q202: source to GND, gate bias from the divider R4 (51 k) from +5 V to the gate node and R5 (100 k) from the gate node to GND, giving about 3.3 V (on by default).
- Control from a Raspberry Pi: connect a GPIO to Q202's gate node and drive it open-drain style. Output low = Q202 off = Q201 off = port off; input / high-Z = port on. 3.3 V logic is safe. Pick a GPIO with a default pull-up (GPIO 5 or 6; avoid GPIO 2 and 3, which have fixed I2C pull-ups), because the default pull-down on GPIO 9 to 27 could hold the node too low during boot. Example with `pinctrl` (check on your OS version): `pinctrl set 5 op dl` for off, `pinctrl set 5 ip pn` for on.
- The port can be switched, for example on a timer, to keep an old battery from sitting at 100 % all the time.
- Optional: the Apple dividers on D+ and D- (drawing above).

#### Optional soft-start (only if a Pi branch is switched later)

If you later fit a driver on a Pi branch, Q1 will switch with the capacitors C2 and C3 behind it, which are charged on every switch-on with an inrush of tens of amps for microseconds. A soft-start limits it: put R6 (1 k) between the driver's drain and Q1's gate and C4 (470 nF) from Q1's gate to source. That slows turn-on to a few tenths of a millisecond (inrush of a few amps) and turn-off to a few milliseconds. These timings are estimates, so check them on the bench. With R6 in place the gate sits at about -4.5 V instead of -5 V, still fine for a logic-level P-FET. The switched USB-A branch has no big capacitors behind Q201, so it does not need this.

### Why high-side P-MOSFET

Switching GND would break the common ground between the devices and can backfeed through data lines. The AO4407A has about 12 mΩ on-resistance, about 40 mV drop at 3 A. Small SOT-23 P-FETs (AO3401) drop about 150 mV, which eats into the undervoltage margin.

### BOM (3 PCBs, 6 branches)

| Ref | Part | Qty |
| --- | --- | --- |
| PSU | 5 V 20 A supply (S-100-5 or Mean Well LRS-100-5 / HDR) | 1 |
| F0 | T2A slow-blow fuse + holder / IEC inlet with fuse | 1 |
| F1 | 15 A fuse + holder | 1 |
| F2 | 3.15 A fast fuse + holder (4 A if a Pi powers USB peripherals) | 5 |
| F2 | 1.6 or 2 A fast fuse + holder (sensors branch) | 1 |
| C1 | 1000 µF low-ESR electrolytic | 1 |
| C2 | 470 µF low-ESR electrolytic or polymer, 10-16 V, at the Pi end. Observe polarity. | 4 |
| C3 | 100 nF ceramic, at the Pi end | 4 |
| Q101, Q201 | AO4407A: P-channel power MOSFET, 30 V, about 12 A, SO-8 SMD. The high-side switch in every branch, on all boards. | 6 |
| gate jumper | solder jumper or 0 Ω resistor, Q1 gate to GND, on every branch without a driver | 5 |
| Q202 | 2N7002: small N-channel MOSFET, 60 V, about 0.2 A, SOT-23 SMD. Only a signal driver: it pulls Q201's gate low from the 3.3 V GPIO. One board only. | 1 |
| R3 | 10 k, gate pull-up to source (with the driver only) | 1 |
| R4 | 51 k (with the driver only) | 1 |
| R5 | 100 k (with the driver only) | 1 |
| R7 | 43 k, optional Apple divider (D+ top) | 1 (optional) |
| R8 | 51 k, optional Apple divider (D+ bottom) | 1 (optional) |
| R9 | 75 k, optional Apple divider (D- top) | 1 (optional) |
| R10 | 51 k, optional Apple divider (D- bottom) | 1 (optional) |
| R6 | 1 k, optional soft-start (only if a Pi branch gets a driver) | optional |
| C4 | 470 nF ceramic (X7R), 10 V or more, optional soft-start | optional |
| connectors | 3× USB-C pigtail, 1× micro-USB pigtail, 2× USB-A socket or breakout | 6 |
| misc | enclosure, strain relief, ferrules, distribution block, 18-20 AWG branch wire | |

### Choosing alternatives for Q1 / Q2

Check every value below in the datasheet before substituting.

**Q1 (power switch, on every branch)**

- Must be P-channel, because it switches the high side.
- Must be logic-level: Rds(on) specified at Vgs = -4.5 V or lower. Here the gate swings only 0 to 5 V, so Vgs is -5 V when on. Types that need -10 V (IRF9540, IRF9Z34) will not turn on fully and will overheat.
- Vds of 20 V or more, and a current rating of at least 2× the fuse (about 8 A or more).
- Lower Rds(on) means less voltage drop to the load. Aim for 30 mΩ or less at 3 A. At 3 A, 12 mΩ drops about 40 mV and 50 mΩ drops about 150 mV. Because Q1 sits in the Pi 4 branches, use a low-Rds(on) part like the AO4407A there. SOT-23 types are only sensible for branches up to about 2 A (USB-A ports).
- Candidates: AO3401A or IRLML6402 (SOT-23, small, 50-65 mΩ), SI4435 or FDS6675 (SO-8, about like the AO4407A).
- SMD only in practice. SO-8 can be hand-soldered or put on a small breakout board.

**Q2 (gate driver)**

- Any small N-channel MOSFET that turns on at 3.3 V gate voltage. It only switches a gate-pull current of well under 1 mA, so the current rating does not matter.
- Check the gate threshold Vgs(th) against 3.3 V. The 2N7002 is at most 2.5 V, which works.
- Candidates: BSS138 (SOT-23, lower threshold, a bit safer at 3.3 V), 2N7000 or BS170 (TO-92 through-hole, easier to solder, higher threshold, so test it).

### Notes

- Optional: a two-pin jumper across Q1 source and drain bypasses the switch manually.
- If a Pi powers USB peripherals (SSD), use a 4 A fuse or give that load its own branch.
- Verify at the end: `vcgencmd get_throttled` on each Pi under load.

## Safety

The supply side carries 230 V mains. Cheap open-frame supplies have exposed mains terminals: use a closed enclosure, strain relief, a bonded PE conductor and finger-safe covers. Build and use at your own risk.

## License

© 2026 Thomas Mohaupt.

- **Hardware design and documentation** (KiCad files, Gerbers, PDF, drawings, README): [Creative Commons Attribution-ShareAlike 4.0 International](https://creativecommons.org/licenses/by-sa/4.0/) (CC BY-SA 4.0), see [LICENSE](LICENSE).
- **Scripts and simulation files** (`pcb/build_pcb.py`, `sim/*.py`, `sim/*.cir`, `sim/*.inc`): [MIT](LICENSE-MIT). Each of these files carries an `SPDX-License-Identifier: MIT` header.
