Write a synthesizable Verilog module named `core_65df6c`.

Ports:
- input        clk
- input         rst_n
- input  [1:0]  x
- output [2:0]  y

Sequential circuit, rising edge of `clk`. It has 3 states; after each edge it is in the state the table gives for (state before the edge, `x` at the edge), and `y` always shows the output listed for the state it is in now (no dependence on `x`). `rst_n` (synchronous, active low) sends it to S0 at the next edge.

| state | `y` | next if `x` = 2'b00 | next if `x` = 2'b01 | next if `x` = 2'b10 | next if `x` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 3'b001 | S2 | S0 | S1 | S1 |
| S1 | 3'b010 | S2 | S0 | S1 | S0 |
| S2 | 3'b111 | S2 | S0 | S0 | S2 |

Example: starting in S0 (just after reset), `x` = 2'b00, 2'b00, 2'b10, 2'b01, 2'b11, 2'b10 on six successive rising edges gives `y` = 3'b111, 3'b111, 3'b001, 3'b001, 3'b010, 3'b010 after those edges.
