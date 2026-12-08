Write a synthesizable Verilog module named `logic_648686`.

Ports:
- input        clk
- input         rst_n
- input         x
- output        y

Behaviour: a Moore state machine with 6 states S0..S5, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `x` sampled on that edge. The output `y` depends only on the current state (column `y`). `rst_n` is a synchronous reset, active low: on a rising edge where it is active the machine goes to S0 regardless of `x`. The state encoding is up to you.

| state | `y` | next if `x` = 0 | next if `x` = 1 |
|---|---|---|---|
| S0 | 0 | S5 | S5 |
| S1 | 0 | S3 | S2 |
| S2 | 0 | S2 | S0 |
| S3 | 0 | S2 | S1 |
| S4 | 1 | S3 | S5 |
| S5 | 1 | S4 | S2 |

Example: starting in S0 (just after reset), `x` = 1, 1, 1, 1, 1, 0 on six successive rising edges gives `y` = 1, 0, 0, 1, 0, 0 after those edges.
