Write a synthesizable Verilog module named `block_73ac58`.

Ports:
- input        clk
- input         clr_n
- input         sel
- output [1:0]  z

Implement this state table as a synchronous Moore machine (rising edge of `clk`). The current state alone determines `z`; the next state is looked up from the current state and `sel`. Reset `clr_n` is synchronous and active low, and puts the machine in S0. Choose any state encoding.

| state | `z` | next if `sel` = 0 | next if `sel` = 1 |
|---|---|---|---|
| S0 | 2'b11 | S1 | S1 |
| S1 | 2'b00 | S2 | S1 |
| S2 | 2'b01 | S2 | S0 |

Example: starting in S0 (just after reset), `sel` = 0, 1, 1, 0, 0, 1 on six successive rising edges gives `z` = 2'b00, 2'b00, 2'b00, 2'b01, 2'b01, 2'b11 after those edges.
