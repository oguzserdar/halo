Write a synthesizable Verilog module named `engine_ea98f9`.

Ports:
- input        clk
- input         clr
- input         sel
- output [2:0]  z

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `z`; the next state is looked up from the current state and `sel`. Reset `clr` is synchronous and active high, and puts the machine in S0. Choose any state encoding.

| state | `z` | next if `sel` = 0 | next if `sel` = 1 |
|---|---|---|---|
| S0 | 3'b000 | S2 | S3 |
| S1 | 3'b001 | S0 | S1 |
| S2 | 3'b100 | S0 | S1 |
| S3 | 3'b000 | S0 | S4 |
| S4 | 3'b100 | S2 | S2 |

Example: starting in S0 (just after reset), `sel` = 1, 1, 1, 0, 0, 1 on six successive rising edges gives `z` = 3'b000, 3'b100, 3'b100, 3'b000, 3'b100, 3'b001 after those edges.
