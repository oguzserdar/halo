Write a synthesizable Verilog module named `path_b356d4`.

Ports:
- input        clk
- input         clr
- input         sel
- output        z

Sequential circuit, rising edge of `clk`. It has 5 states; after each edge it is in the state the table gives for (state before the edge, `sel` at the edge), and `z` always shows the output listed for the state it is in now (no dependence on `sel`). `clr` (synchronous, active high) sends it to S0 at the next edge.

| state | `z` | next if `sel` = 0 | next if `sel` = 1 |
|---|---|---|---|
| S0 | 0 | S4 | S2 |
| S1 | 0 | S4 | S4 |
| S2 | 0 | S1 | S3 |
| S3 | 1 | S0 | S0 |
| S4 | 1 | S4 | S3 |

Example: starting in S0 (just after reset), `sel` = 1, 1, 0, 1, 0, 1 on six successive rising edges gives `z` = 0, 1, 0, 0, 0, 1 after those edges.
