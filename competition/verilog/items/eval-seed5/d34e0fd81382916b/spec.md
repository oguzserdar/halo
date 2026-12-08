Write a synthesizable Verilog module named `path_7cc3f4`.

Ports:
- input        clk
- input         rst
- input  [1:0]  x
- output        y

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `y`; the next state is looked up from the current state and `x`. Reset `rst` is synchronous and active high, and puts the machine in S0. Choose any state encoding.

| state | `y` | next if `x` = 2'b00 | next if `x` = 2'b01 | next if `x` = 2'b10 | next if `x` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 0 | S0 | S1 | S2 | S2 |
| S1 | 1 | S1 | S2 | S1 | S0 |
| S2 | 1 | S0 | S0 | S2 | S1 |

Example: starting in S0 (just after reset), `x` = 2'b00, 2'b01, 2'b11, 2'b11, 2'b01, 2'b10 on six successive rising edges gives `y` = 0, 1, 0, 1, 0, 1 after those edges.
