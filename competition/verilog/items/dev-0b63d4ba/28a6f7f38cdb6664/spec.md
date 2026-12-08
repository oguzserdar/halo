Write a synthesizable Verilog module named `core_1ee7d5`.

Ports:
- input        clk
- input         rst_n
- input  [1:0]  a
- output        q

Behaviour: a Moore state machine with 3 states S0..S2, clocked on the rising edge of `clk`. On every rising edge the machine moves to the next state given by the table below for its current state and the value of `a` sampled on that edge. The output `q` depends only on the current state (column `q`). `rst_n` is a synchronous reset, active low: on a rising edge where it is active the machine goes to S0 regardless of `a`. The state encoding is up to you.

| state | `q` | next if `a` = 2'b00 | next if `a` = 2'b01 | next if `a` = 2'b10 | next if `a` = 2'b11 |
|---|---|---|---|---|---|
| S0 | 1 | S0 | S2 | S2 | S2 |
| S1 | 0 | S2 | S1 | S0 | S2 |
| S2 | 1 | S0 | S2 | S1 | S0 |

Example: starting in S0 (just after reset), `a` = 2'b11, 2'b00, 2'b10, 2'b01, 2'b11, 2'b01 on six successive rising edges gives `q` = 1, 1, 1, 1, 1, 1 after those edges.
