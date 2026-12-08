Write a synthesizable Verilog module named `logic_63a9fa`.

Ports:
- input        clk
- input         rst
- input         a
- output        q

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `q`; the next state is looked up from the current state and `a`. Reset `rst` is synchronous and active high, and puts the machine in S0. Choose any state encoding.

| state | `q` | next if `a` = 0 | next if `a` = 1 |
|---|---|---|---|
| S0 | 0 | S1 | S0 |
| S1 | 0 | S3 | S2 |
| S2 | 0 | S1 | S1 |
| S3 | 1 | S0 | S0 |

Example: starting in S0 (just after reset), `a` = 1, 1, 0, 0, 1, 1 on six successive rising edges gives `q` = 0, 0, 0, 1, 0, 0 after those edges.
