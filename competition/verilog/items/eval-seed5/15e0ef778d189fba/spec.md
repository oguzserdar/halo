Write a synthesizable Verilog module named `unit_f947bc`.

Ports:
- input        clk
- input         rst
- input         x
- output [2:0]  y

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `y`; the next state is looked up from the current state and `x`. Reset `rst` is synchronous and active high, and puts the machine in S0. Choose any state encoding.

| state | `y` | next if `x` = 0 | next if `x` = 1 |
|---|---|---|---|
| S0 | 3'b011 | S2 | S4 |
| S1 | 3'b110 | S1 | S5 |
| S2 | 3'b000 | S1 | S0 |
| S3 | 3'b010 | S5 | S5 |
| S4 | 3'b000 | S5 | S0 |
| S5 | 3'b111 | S1 | S3 |

Example: starting in S0 (just after reset), `x` = 0, 1, 1, 1, 1, 0 on six successive rising edges gives `y` = 3'b000, 3'b011, 3'b000, 3'b011, 3'b000, 3'b111 after those edges.
