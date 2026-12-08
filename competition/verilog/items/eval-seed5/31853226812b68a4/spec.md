Write a synthesizable Verilog module named `stage_342c59`.

Ports:
- input        clk
- input         rst
- input         x
- output        y

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `y`; the next state is looked up from the current state and `x`. Reset `rst` is synchronous and active high, and puts the machine in S0. Choose any state encoding.

| state | `y` | next if `x` = 0 | next if `x` = 1 |
|---|---|---|---|
| S0 | 1 | S2 | S1 |
| S1 | 1 | S2 | S3 |
| S2 | 0 | S3 | S1 |
| S3 | 0 | S1 | S1 |

Example: starting in S0 (just after reset), `x` = 1, 0, 0, 0, 1, 1 on six successive rising edges gives `y` = 1, 0, 0, 1, 0, 1 after those edges.
