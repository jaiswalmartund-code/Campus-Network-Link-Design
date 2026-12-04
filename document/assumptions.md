# Campus Link Design Assumptions

The [datasheet workbook](../data/campus_link_datasheet_values.xlsx) supports the catalogue values in [media.csv](../data/media.csv). The workbook-based rerun on 3 December 2026 changed L4 from single-mode fibre to OM3 with the selected 1,000 m SX configuration. L4's modeled receive power is −12.30 dBm and its margin is 4.70 dB against a 3 dB minimum. The change reduced the baseline from 94,060 to 88,060 cost units.

## Availability

- Each link has two transceivers in series: transmitter availability multiplied by cable availability multiplied by receiver availability.
- The model scales each medium’s failure rate by link length and converts the result to mean time between failures (MTBF). It reads mean time to repair (MTTR) from `data/media.csv`. The per-medium `mtbf_h` field is retained in the catalogue for compatibility. Availability uses the length-adjusted failure rate.
- The transceiver MTBF and MTTR come from `data/params.csv` and apply to both transceivers on each link.
- A spare link doubles the link cost and is assumed to fail independently from the primary link.
- The spare crossing rate comes from `((A_transceiver^2 / A_target) - 1) / (length_km × cable_MTTR_h)`, which sets the single-link modeled availability equal to the requirement.

### Availability inputs

These are planning assumptions for the baseline coursework scenario. They preserve the existing copper, fibre and radio comparison. [ITU-T G.911](https://www.itu.int/rec/T-REC-G.911-199704-I/en) defines fibre reliability and maintainability parameters and provides prediction methods. The numerical values below are campus scenario inputs. Replace them with equipment reliability data and measured repair times when those become available.

| Component | CSV field | Value | Unit |
|---|---|---:|---|
| `cat6` | `cable_failure_rate_per_km` | 1e-5 | Failures per km-hour |
| `cat6` | `mttr_h` | 8 | Hours |
| `om3` | `cable_failure_rate_per_km` | 1e-5 | Failures per km-hour |
| `om3` | `mttr_h` | 12 | Hours |
| `smf` | `cable_failure_rate_per_km` | 1e-5 | Failures per km-hour |
| `smf` | `mttr_h` | 12 | Hours |
| `radio` | `cable_failure_rate_per_km` | 1e-5 | Failures per km-hour in the model’s link-length approximation |
| `radio` | `mttr_h` | 2 | Hours |
| `transceiver` | `transceiver_mtbf_h` | 500000 | Hours |
| `transceiver` | `transceiver_mttr_h` | 4 | Hours |

The common failure rate isolates the effect of length and repair time. The baseline assigns longer repair windows to fibre, an eight-hour window to copper and a two-hour restoration window to radio. It assumes a four-hour transceiver replacement window. These durations represent the project’s maintenance scenario. They are estimates of operating conditions.

## Physical Model

- Noise includes thermal noise, crosstalk noise, and the normal or heavy EMI value selected from the CSV.
- Cat6 uses PAM-5 with `M=5` signal levels over 4 pairs. OM3, SMF, and radio use the CSV-provided `M` and pair counts currently set to 2 levels and 1 pair.

## Shortfall Policy

- Availability shortfall is extra downtime divided by target downtime and is uncapped. Length, rate, power, and SNR hard terms are capped at 1.0. All equal-weight terms and the cap policy are assumptions; downgrade rankings depend on them.
- The tiered selector treats length, power, SNR, and rate shortfalls as HARD because those failures prevent the link from meeting its service requirement. Availability is SOFT because the link can still carry traffic while missing its uptime target.
- Tiered selection minimizes the number and total size of HARD failures before minimizing SOFT availability shortfall; this is a policy choice rather than a physical law.

## Interface Assumptions

- Duplex is recorded as full.
- Simplex behavior is assumed rather than simulated.
