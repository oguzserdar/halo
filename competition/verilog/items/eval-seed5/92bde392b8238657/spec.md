Write a synthesizable Verilog module named `path_10b9fd`.

Ports:
- input        clk
- input         clr_n
- input         sel
- output        z

Sequential circuit, rising edge of `clk`. It has 3 states; after each edge it is in the state the table gives for (state before the edge, `sel` at the edge), and `z` always shows the output listed for the state it is in now (no dependence on `sel`). `clr_n` (synchronous, active low) sends it to S0 at the next edge.

| state | `z` | next if `sel` = 0 | next if `sel` = 1 |
|---|---|---|---|
| S0 | 0 | S1 | S0 |
| S1 | 1 | S0 | S2 |
| S2 | 0 | S0 | S0 |

Example: starting in S0 (just after reset), `sel` = 1, 1, 0, 1, 0, 0 on six successive rising edges gives `z` = 0, 0, 1, 0, 0, 1 after those edges.
