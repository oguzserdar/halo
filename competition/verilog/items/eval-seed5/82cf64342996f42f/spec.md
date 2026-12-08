Write a synthesizable Verilog module named `block_ab6fbd`.

Ports:
- input        clk
- input         rst_n
- input         a
- output [2:0]  q

Sequential circuit, rising edge of `clk`. It has 4 states; after each edge it is in the state the table gives for (state before the edge, `a` at the edge), and `q` always shows the output listed for the state it is in now (no dependence on `a`). `rst_n` (synchronous, active low) sends it to S0 at the next edge.

| state | `q` | next if `a` = 0 | next if `a` = 1 |
|---|---|---|---|
| S0 | 3'b011 | S0 | S1 |
| S1 | 3'b100 | S3 | S1 |
| S2 | 3'b010 | S0 | S3 |
| S3 | 3'b010 | S1 | S2 |

Example: starting in S0 (just after reset), `a` = 1, 1, 0, 0, 1, 1 on six successive rising edges gives `q` = 3'b100, 3'b100, 3'b010, 3'b100, 3'b100, 3'b100 after those edges.
