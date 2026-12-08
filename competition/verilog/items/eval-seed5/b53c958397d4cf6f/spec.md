Write a synthesizable Verilog module named `core_6d2f7e`.

Ports:
- input        clk
- input         rst
- input  [1:0]  x
- output        y

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `y`; the next state is looked up from the current state and `x`. Reset `rst` is synchronous and active high, and puts the machine in S0. Choose any state encoding.

| state | `y` | next if `x` = 2'b00 | next if `x` = 2'b01 | next if `x` = 2'b10 | next if `x` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 1 | S4 | S0 | S2 | S1 |
| S1 | 0 | S2 | S1 | S3 | S1 |
| S2 | 1 | S0 | S1 | S2 | S0 |
| S3 | 1 | S2 | S3 | S3 | S4 |
| S4 | 1 | S3 | S1 | S0 | S1 |

Example: starting in S0 (just after reset), `x` = 2'b11, 2'b10, 2'b11, 2'b01, 2'b01, 2'b01 on six successive rising edges gives `y` = 0, 1, 1, 0, 0, 0 after those edges.
