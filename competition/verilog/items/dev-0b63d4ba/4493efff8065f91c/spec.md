Write a synthesizable Verilog module named `path_1f4e76`.

Ports:
- input        clk
- input         rst
- input  [1:0]  x
- output        y

Sequential circuit, rising edge of `clk`. It has 3 states; after each edge it is in the state the table gives for (state before the edge, `x` at the edge), and `y` always shows the output listed for the state it is in now (no dependence on `x`). `rst` (synchronous, active high) sends it to S0 at the next edge.

| state | `y` | next if `x` = 2'b00 | next if `x` = 2'b01 | next if `x` = 2'b10 | next if `x` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 0 | S2 | S2 | S0 | S1 |
| S1 | 1 | S2 | S1 | S2 | S2 |
| S2 | 0 | S0 | S2 | S2 | S2 |

Example: starting in S0 (just after reset), `x` = 2'b10, 2'b11, 2'b10, 2'b11, 2'b01, 2'b01 on six successive rising edges gives `y` = 0, 1, 0, 0, 0, 0 after those edges.
