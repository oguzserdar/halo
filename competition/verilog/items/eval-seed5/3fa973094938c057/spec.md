Write a synthesizable Verilog module named `logic_020180`.

Ports:
- input        clk
- input         rst
- input         x
- output [1:0]  y

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `y`; the next state is looked up from the current state and `x`. Reset `rst` is synchronous and active high, and puts the machine in S0. Choose any state encoding.

| state | `y` | next if `x` = 0 | next if `x` = 1 |
|---|---|---|---|
| S0 | 2'b11 | S1 | S3 |
| S1 | 2'b01 | S2 | S4 |
| S2 | 2'b00 | S3 | S5 |
| S3 | 2'b11 | S4 | S5 |
| S4 | 2'b10 | S4 | S0 |
| S5 | 2'b00 | S4 | S0 |

Example: starting in S0 (just after reset), `x` = 1, 1, 1, 0, 0, 1 on six successive rising edges gives `y` = 2'b11, 2'b00, 2'b11, 2'b01, 2'b00, 2'b00 after those edges.
