Write a synthesizable Verilog module named `logic_3358cc`.

Ports:
- input        clk
- input         reset
- input  [1:0]  ctl
- output        flags

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `flags`; the next state is looked up from the current state and `ctl`. Reset `reset` is synchronous and active high, and puts the machine in S0. Choose any state encoding.

| state | `flags` | next if `ctl` = 2'b00 | next if `ctl` = 2'b01 | next if `ctl` = 2'b10 | next if `ctl` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 0 | S5 | S0 | S0 | S2 |
| S1 | 0 | S0 | S1 | S2 | S3 |
| S2 | 1 | S3 | S4 | S2 | S4 |
| S3 | 0 | S1 | S1 | S0 | S2 |
| S4 | 0 | S0 | S5 | S1 | S2 |
| S5 | 1 | S3 | S5 | S4 | S4 |

Example: starting in S0 (just after reset), `ctl` = 2'b01, 2'b10, 2'b01, 2'b01, 2'b10, 2'b10 on six successive rising edges gives `flags` = 0, 0, 0, 0, 0, 0 after those edges.
