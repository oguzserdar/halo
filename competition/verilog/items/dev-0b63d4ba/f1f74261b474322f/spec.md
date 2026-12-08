Write a synthesizable Verilog module named `cell_6c3494`.

Ports:
- input        clk
- input         rst
- input         a
- output        q

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `q`; the next state is looked up from the current state and `a`. Reset `rst` is synchronous and active high, and puts the machine in S0. Choose any state encoding.

| state | `q` | next if `a` = 0 | next if `a` = 1 |
|---|---|---|---|
| S0 | 0 | S0 | S1 |
| S1 | 1 | S2 | S4 |
| S2 | 1 | S3 | S0 |
| S3 | 0 | S2 | S3 |
| S4 | 0 | S2 | S2 |

Example: starting in S0 (just after reset), `a` = 0, 0, 1, 1, 0, 0 on six successive rising edges gives `q` = 0, 0, 1, 0, 1, 0 after those edges.
