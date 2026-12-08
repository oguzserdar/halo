Write a synthesizable Verilog module named `core_fc17f6`.

Ports:
- input        clk
- input         clr_n
- input  [1:0]  sel
- output [2:0]  z

Sequential circuit, rising edge of `clk`. It has 3 states; after each edge it is in the state the table gives for (state before the edge, `sel` at the edge), and `z` always shows the output listed for the state it is in now (no dependence on `sel`). `clr_n` (synchronous, active low) sends it to S0 at the next edge.

| state | `z` | next if `sel` = 2'b00 | next if `sel` = 2'b01 | next if `sel` = 2'b10 | next if `sel` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 3'b100 | S2 | S2 | S0 | S2 |
| S1 | 3'b010 | S1 | S0 | S2 | S0 |
| S2 | 3'b011 | S0 | S1 | S0 | S2 |

Example: starting in S0 (just after reset), `sel` = 2'b10, 2'b11, 2'b00, 2'b01, 2'b01, 2'b11 on six successive rising edges gives `z` = 3'b100, 3'b011, 3'b100, 3'b011, 3'b010, 3'b100 after those edges.
