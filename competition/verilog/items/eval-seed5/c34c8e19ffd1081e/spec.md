Write a synthesizable Verilog module named `unit_447438`.

Ports:
- input        clk
- input         clr
- input         sel
- output [1:0]  z

Sequential circuit, rising edge of `clk`. It has 3 states; after each edge it is in the state the table gives for (state before the edge, `sel` at the edge), and `z` always shows the output listed for the state it is in now (no dependence on `sel`). `clr` (synchronous, active high) sends it to S0 at the next edge.

| state | `z` | next if `sel` = 0 | next if `sel` = 1 |
|---|---|---|---|
| S0 | 2'b01 | S1 | S1 |
| S1 | 2'b01 | S1 | S2 |
| S2 | 2'b10 | S2 | S0 |

Example: starting in S0 (just after reset), `sel` = 1, 0, 0, 0, 1, 1 on six successive rising edges gives `z` = 2'b01, 2'b01, 2'b01, 2'b01, 2'b10, 2'b01 after those edges.
