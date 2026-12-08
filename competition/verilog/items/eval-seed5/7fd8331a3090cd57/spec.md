Write a synthesizable Verilog module named `unit_2b8540`.

Ports:
- input        clk
- input         clr_n
- input         sel
- output [2:0]  z

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `z`; the next state is looked up from the current state and `sel`. Reset `clr_n` is synchronous and active low, and puts the machine in S0. Choose any state encoding.

| state | `z` | next if `sel` = 0 | next if `sel` = 1 |
|---|---|---|---|
| S0 | 3'b000 | S1 | S0 |
| S1 | 3'b001 | S2 | S0 |
| S2 | 3'b110 | S1 | S0 |

Example: starting in S0 (just after reset), `sel` = 1, 0, 1, 1, 1, 1 on six successive rising edges gives `z` = 3'b000, 3'b001, 3'b000, 3'b000, 3'b000, 3'b000 after those edges.
