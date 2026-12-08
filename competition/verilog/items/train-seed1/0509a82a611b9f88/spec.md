Write a synthesizable Verilog module named `stage_11b06e`.

Ports:
- input        clk
- input         clr_n
- input         ce
- output [9:0]  value

Behaviour: a 10-bit linear-feedback shift register whose state is the output `value`. All changes happen on the rising edge of `clk`. `clr_n` is a synchronous reset, active low: on an edge where it is active, `value` becomes 10'd928. Otherwise, when `ce` is 1 the register advances one step, and when `ce` is 0 it holds its value. Fibonacci form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves, and bit 9 receives the feedback bit, the XOR of the current (pre-shift) bits 0, 1, 8 and 9 of `value`.

Example: After a reset `value` = 10'b1110100000; three advancing edges then give 10'b0111010000, 10'b1011101000, 10'b1101110100.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
