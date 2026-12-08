Write a synthesizable Verilog module named `block_5f976d`.

Ports:
- input        clk
- input         rst
- input         a
- output        q

Sequential circuit, rising edge of `clk`. It has 3 states; after each edge it is in the state the table gives for (state before the edge, `a` at the edge), and `q` always shows the output listed for the state it is in now (no dependence on `a`). `rst` (synchronous, active high) sends it to S0 at the next edge.

| state | `q` | next if `a` = 0 | next if `a` = 1 |
|---|---|---|---|
| S0 | 1 | S1 | S0 |
| S1 | 0 | S2 | S1 |
| S2 | 0 | S0 | S1 |

Example: starting in S0 (just after reset), `a` = 0, 0, 1, 1, 0, 1 on six successive rising edges gives `q` = 0, 0, 0, 0, 0, 0 after those edges.
