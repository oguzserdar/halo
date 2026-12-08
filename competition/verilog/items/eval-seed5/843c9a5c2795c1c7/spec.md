Write a synthesizable Verilog module named `logic_33e38b`.

Ports:
- input        clk
- input         rst
- input         a
- output [2:0]  q

Sequential circuit, rising edge of `clk`. It has 5 states; after each edge it is in the state the table gives for (state before the edge, `a` at the edge), and `q` always shows the output listed for the state it is in now (no dependence on `a`). `rst` (synchronous, active high) sends it to S0 at the next edge.

| state | `q` | next if `a` = 0 | next if `a` = 1 |
|---|---|---|---|
| S0 | 3'b100 | S1 | S3 |
| S1 | 3'b000 | S0 | S3 |
| S2 | 3'b110 | S4 | S3 |
| S3 | 3'b110 | S3 | S2 |
| S4 | 3'b110 | S4 | S1 |

Example: starting in S0 (just after reset), `a` = 1, 1, 1, 0, 0, 0 on six successive rising edges gives `q` = 3'b110, 3'b110, 3'b110, 3'b110, 3'b110, 3'b110 after those edges.
