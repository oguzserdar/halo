Write a synthesizable Verilog module named `stage_24f59c`.

Ports:
- input        clk
- input         rst
- input         x
- output [2:0]  y

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `y`; the next state is looked up from the current state and `x`. Reset `rst` is synchronous and active high, and puts the machine in S0. Choose any state encoding.

| state | `y` | next if `x` = 0 | next if `x` = 1 |
|---|---|---|---|
| S0 | 3'b100 | S0 | S3 |
| S1 | 3'b100 | S3 | S0 |
| S2 | 3'b000 | S0 | S1 |
| S3 | 3'b011 | S2 | S1 |

Example: starting in S0 (just after reset), `x` = 0, 1, 1, 1, 0, 0 on six successive rising edges gives `y` = 3'b100, 3'b011, 3'b100, 3'b100, 3'b100, 3'b100 after those edges.
