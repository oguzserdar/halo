Write a synthesizable Verilog module named `core_93e865`.

Ports:
- input        clk
- input         clr
- input  [1:0]  sel
- output [2:0]  z

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `z`; the next state is looked up from the current state and `sel`. Reset `clr` is synchronous and active high, and puts the machine in S0. Choose any state encoding.

| state | `z` | next if `sel` = 2'b00 | next if `sel` = 2'b01 | next if `sel` = 2'b10 | next if `sel` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 3'b010 | S2 | S1 | S2 | S2 |
| S1 | 3'b001 | S2 | S2 | S1 | S0 |
| S2 | 3'b011 | S0 | S2 | S2 | S2 |

Example: starting in S0 (just after reset), `sel` = 2'b10, 2'b00, 2'b00, 2'b00, 2'b10, 2'b10 on six successive rising edges gives `z` = 3'b011, 3'b010, 3'b011, 3'b010, 3'b011, 3'b011 after those edges.
