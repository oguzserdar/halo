Write a synthesizable Verilog module named `logic_f33692`.

Ports:
- input        clk
- input         rst
- input  [1:0]  x
- output [2:0]  y

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `y`; the next state is looked up from the current state and `x`. Reset `rst` is synchronous and active high, and puts the machine in S0. Choose any state encoding.

| state | `y` | next if `x` = 2'b00 | next if `x` = 2'b01 | next if `x` = 2'b10 | next if `x` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 3'b100 | S3 | S4 | S1 | S4 |
| S1 | 3'b100 | S2 | S4 | S3 | S4 |
| S2 | 3'b101 | S2 | S2 | S4 | S2 |
| S3 | 3'b101 | S0 | S0 | S0 | S1 |
| S4 | 3'b011 | S0 | S3 | S0 | S0 |

Example: starting in S0 (just after reset), `x` = 2'b11, 2'b10, 2'b11, 2'b01, 2'b11, 2'b10 on six successive rising edges gives `y` = 3'b011, 3'b100, 3'b011, 3'b101, 3'b100, 3'b101 after those edges.
