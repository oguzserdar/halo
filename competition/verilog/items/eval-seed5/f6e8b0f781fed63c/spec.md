Write a synthesizable Verilog module named `engine_2dc963`.

Ports:
- input        clk
- input         rst
- input         a
- output        q

Sequential circuit, rising edge of `clk`. It has 5 states; after each edge it is in the state the table gives for (state before the edge, `a` at the edge), and `q` always shows the output listed for the state it is in now (no dependence on `a`). `rst` (synchronous, active high) sends it to S0 at the next edge.

| state | `q` | next if `a` = 0 | next if `a` = 1 |
|---|---|---|---|
| S0 | 0 | S1 | S0 |
| S1 | 0 | S0 | S2 |
| S2 | 1 | S0 | S3 |
| S3 | 0 | S4 | S3 |
| S4 | 1 | S4 | S0 |

Example: starting in S0 (just after reset), `a` = 1, 0, 1, 1, 0, 1 on six successive rising edges gives `q` = 0, 0, 1, 0, 1, 0 after those edges.
