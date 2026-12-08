Write a synthesizable Verilog module named `unit_c05bc7`.

Ports:
- input        clk
- input         rst_n
- input         x
- output        y

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `y`; the next state is looked up from the current state and `x`. Reset `rst_n` is synchronous and active low, and puts the machine in S0. Choose any state encoding.

| state | `y` | next if `x` = 0 | next if `x` = 1 |
|---|---|---|---|
| S0 | 1 | S0 | S3 |
| S1 | 1 | S4 | S2 |
| S2 | 1 | S5 | S0 |
| S3 | 0 | S3 | S4 |
| S4 | 0 | S2 | S1 |
| S5 | 1 | S2 | S3 |

Example: starting in S0 (just after reset), `x` = 1, 1, 1, 0, 0, 1 on six successive rising edges gives `y` = 0, 0, 1, 0, 1, 1 after those edges.
