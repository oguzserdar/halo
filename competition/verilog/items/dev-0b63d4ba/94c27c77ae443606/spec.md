Write a synthesizable Verilog module named `logic_379621`.

Ports:
- input        clk
- input         reset_n
- input         ctl
- output        flags

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `flags`; the next state is looked up from the current state and `ctl`. Reset `reset_n` is synchronous and active low, and puts the machine in S0. Choose any state encoding.

| state | `flags` | next if `ctl` = 0 | next if `ctl` = 1 |
|---|---|---|---|
| S0 | 1 | S0 | S2 |
| S1 | 1 | S2 | S0 |
| S2 | 0 | S0 | S1 |

Example: starting in S0 (just after reset), `ctl` = 0, 0, 1, 0, 0, 1 on six successive rising edges gives `flags` = 1, 1, 0, 1, 1, 0 after those edges.
