Write a synthesizable Verilog module named `unit_5fc6cc`.

Ports:
- input        clk
- input         rst
- input         a
- output        q

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `q`; the next state is looked up from the current state and `a`. Reset `rst` is synchronous and active high, and puts the machine in S0. Choose any state encoding.

| state | `q` | next if `a` = 0 | next if `a` = 1 |
|---|---|---|---|
| S0 | 1 | S1 | S2 |
| S1 | 0 | S2 | S3 |
| S2 | 1 | S2 | S0 |
| S3 | 1 | S3 | S2 |

Example: starting in S0 (just after reset), `a` = 0, 1, 0, 1, 1, 1 on six successive rising edges gives `q` = 0, 1, 1, 1, 1, 1 after those edges.
