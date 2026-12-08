Write a synthesizable Verilog module named `block_453e58`.

Ports:
- input        clk
- input         srst_n
- input         step
- input         set
- input  [6:0]  init
- output [6:0]  out

Sequential circuit (rising edge of `clk`, all controls synchronous). `out` is a 7-bit register used as a linear-feedback shift register. Fibonacci form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves, and bit 6 receives the feedback bit, the XOR of the current (pre-shift) bits 0 and 1 of `out`. `srst_n` is a synchronous reset, active low: on an edge where it is active, `out` becomes 7'd75. Else, when `set` is 1, `out` is loaded with `init` (regardless of `step`). When `step` is 0 (and no reset or load is active), `out` keeps its value.

After a reset `out` = 7'b1001011; three advancing edges then give 7'b0100101, 7'b1010010, 7'b1101001.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
