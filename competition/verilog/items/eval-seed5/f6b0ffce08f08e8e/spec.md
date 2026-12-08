Write a synthesizable Verilog module named `block_7e54b5`.

Ports:
- input        clk
- input         reset
- input         ctl
- output        flags

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `flags`; the next state is looked up from the current state and `ctl`. Reset `reset` is synchronous and active high, and puts the machine in S0. Choose any state encoding.

| state | `flags` | next if `ctl` = 0 | next if `ctl` = 1 |
|---|---|---|---|
| S0 | 0 | S3 | S1 |
| S1 | 1 | S2 | S3 |
| S2 | 1 | S2 | S0 |
| S3 | 1 | S3 | S1 |

Example: starting in S0 (just after reset), `ctl` = 1, 0, 1, 1, 0, 0 on six successive rising edges gives `flags` = 1, 1, 0, 1, 1, 1 after those edges.
