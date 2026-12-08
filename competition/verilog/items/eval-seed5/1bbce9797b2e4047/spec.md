Write a synthesizable Verilog module named `engine_10884b`.

Ports:
- input        clk
- input         rst
- input  [1:0]  a
- output [1:0]  q

Sequential circuit, rising edge of `clk`. It has 5 states; after each edge it is in the state the table gives for (state before the edge, `a` at the edge), and `q` always shows the output listed for the state it is in now (no dependence on `a`). `rst` (synchronous, active high) sends it to S0 at the next edge.

| state | `q` | next if `a` = 2'b00 | next if `a` = 2'b01 | next if `a` = 2'b10 | next if `a` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 2'b00 | S1 | S3 | S2 | S3 |
| S1 | 2'b01 | S4 | S4 | S1 | S4 |
| S2 | 2'b00 | S3 | S0 | S3 | S3 |
| S3 | 2'b01 | S0 | S2 | S2 | S0 |
| S4 | 2'b00 | S0 | S4 | S1 | S4 |

Example: starting in S0 (just after reset), `a` = 2'b01, 2'b11, 2'b11, 2'b01, 2'b10, 2'b10 on six successive rising edges gives `q` = 2'b01, 2'b00, 2'b01, 2'b00, 2'b01, 2'b00 after those edges.
