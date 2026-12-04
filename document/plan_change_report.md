# Campus Link Design — CEP 2 and CEP 3 update

3 December 2026

The workbook at `data/campus_link_datasheet_values.xlsx` was mapped to the model's `data/media.csv`. The rerun evaluated 24 link–media options and selected the minimum-cost feasible baseline among 4,096 combinations.

| Link | Medium after import | Spare | Cost |
|---|---|---|---:|
| L1 | Cat6 | No | 180 |
| L2 | Cat6 | No | 280 |
| L3 | OM3 with armouring allowance | No | 1,800 |
| L4 | OM3 with 1000BASE-SX optics | No | 3,000 |
| L5 | Single-mode fibre | Yes | 33,600 |
| L6 | Single-mode fibre | Yes | 49,200 |
| **Total** | | | **88,060** |

L4 is the only option that changed from rejected to feasible. In the revised model, 600 m falls within the selected SX configuration's 1,000 m reach. The modeled optical receive power is −12.30 dBm and the margin is 4.70 dB, above the 3 dB minimum. The L4 cost falls from 9,000 to 3,000, reducing the baseline from 94,060 to 88,060 and leaving 8,940 under the 97,000 budget.

At a 15% budget cut, the cap is 82,450 and no fully compliant plan fits. The severity-tiered selector costs 71,260 by dropping the L5 spare. The modeled L5 availability falls to about 99.9840% against a 99.99% target. The sweep first flags L5 at a 10% budget cut in one-percentage-point steps. The separate default greedy fallback also flags L5, but chooses a media substitution. The milestone sheet uses the severity-tiered result.

## Workbook mapping

| Parameter | Previous | Applied | Workbook basis |
|---|---:|---:|---|
| Cat6 loss at 100 MHz (dB/100 m) | 22 | 19.8 | Cat6 rows 4–5, Leviton and Belden |
| OM3 cabled loss at 850 nm (dB/km) | 2.5 | 3.0 | OM3 row 7, Corning PGSF02 cabled maximum |
| OM3 SX reach (m) | 550 | 1,000 | OM3 rows 12–13, selected Cisco SX configuration with 2,000 MHz·km OM3 |
| SX transmit power (dBm) | −3 | −9.5 | Transceivers row 10, minimum transmit power |
| SX receive power threshold (dBm) | −18 | −17 | Transceivers row 11, lower bound of the receive range for the same SX configuration |
| OS2 cabled loss at 1310 nm (dB/km) | 0.35 | 0.38 | OS2 row 6, conservative modeling choice from the workbook's cabled-fibre value |
| LX transmit power (dBm) | −9 | −9.5 | Transceivers row 6, minimum transmit power |

Cat6's rated bandwidth is 250 MHz in the workbook. The model uses the 100 MHz analysis point to match the loss value at that frequency. The workbook confirms the Cat6 four-pair and 100 m inputs, the OM3 2,000 MHz·km input and the LX −20 dBm receive threshold. The OM3 reach is equipment-specific. Connector loss, pricing, MTBF, MTTR and failure rates remain model assumptions. The radio inputs remain the existing optional comparison.

## Verification

- All 43 analytical audit checks passed. Worked checks returned 17.82 dB Cat6 attenuation on L2 and −11.184 dBm receive power with 8.816 dB margin on L6.
- The full test suite finished with 130 passed and one expected failure for reliability placeholders without datasheet citations. Scenario-independent checks use the active inputs. Two exact greedy-downgrade assertions use their original pre-import scenario.
- The numerical outputs were rerun with the existing project calculations. The sensitivity chart was regenerated from the new CSV with Pillow because Matplotlib could not run in the available Python environment. The input-independent line-code spectrum is the existing plot.
- Packet Tracer connectivity and failover demonstration is pending.
