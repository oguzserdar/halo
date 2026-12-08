Write a synthesizable Verilog module named `unit_9f543e`.

Ports:
- input        clk
- input         rst
- input  [1:0]  a
- output        q

Sequential circuit, rising edge of `clk`. It has 5 states; after each edge it is in the state the table gives for (state before the edge, `a` at the edge), and `q` always shows the output listed for the state it is in now (no dependence on `a`). `rst` (synchronous, active high) sends it to S0 at the next edge.

| state | `q` | next if `a` = 2'b00 | next if `a` = 2'b01 | next if `a` = 2'b10 | next if `a` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 0 | S3 | S0 | S2 | S4 |
| S1 | 1 | S2 | S0 | S0 | S3 |
| S2 | 0 | S1 | S2 | S2 | S4 |
| S3 | 0 | S2 | S4 | S2 | S2 |
| S4 | 0 | S0 | S0 | S0 | S0 |

Example: starting in S0 (just after reset), `a` = 2'b10, 2'b10, 2'b01, 2'b10, 2'b00, 2'b00 on six successive rising edges gives `q` = 0, 0, 0, 0, 1, 0 after those edges.
