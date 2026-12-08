Write a synthesizable Verilog module named `path_713917`.

Ports:
- input        clk
- input         srst_n
- input         step
- input         set
- input  [6:0]  init
- output [6:0]  out

Behaviour: a 7-bit linear-feedback shift register whose state is the output `out`. All changes happen on the rising edge of `clk`. `srst_n` is a synchronous reset, active low: on an edge where it is active, `out` becomes 7'd10. Else, when `set` is 1, `out` is loaded with `init` (regardless of `step`). Otherwise, when `step` is 1 the register advances one step, and when `step` is 0 it holds its value. Fibonacci form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 6 leaves, and bit 0 receives the feedback bit, the XOR of the current (pre-shift) bits 4 and 6 of `out`.

Example: After a reset `out` = 7'b0001010; three advancing edges then give 7'b0010100, 7'b0101001, 7'b1010010.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
