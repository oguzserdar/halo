Write a synthesizable Verilog module named `engine_deca1c`.

Ports:
- input        clk
- input         rst_n
- input         a
- output        q

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `q`; the next state is looked up from the current state and `a`. Reset `rst_n` is synchronous and active low, and puts the machine in S0. Choose any state encoding.

| state | `q` | next if `a` = 0 | next if `a` = 1 |
|---|---|---|---|
| S0 | 0 | S2 | S2 |
| S1 | 1 | S2 | S3 |
| S2 | 1 | S3 | S1 |
| S3 | 0 | S1 | S4 |
| S4 | 1 | S3 | S0 |

Example: starting in S0 (just after reset), `a` = 1, 0, 1, 1, 0, 1 on six successive rising edges gives `q` = 1, 0, 1, 0, 1, 1 after those edges.
