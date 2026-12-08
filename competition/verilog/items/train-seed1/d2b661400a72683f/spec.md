Write a synthesizable Verilog module named `logic_b39536`.

Ports:
- input        clk
- input         clr_n
- input         ce
- output [9:0]  value

Behaviour: a 10-bit linear-feedback shift register whose state is the output `value`. All changes happen on the rising edge of `clk`. `clr_n` is a synchronous reset, active low: on an edge where it is active, `value` becomes 10'd348. Otherwise, when `ce` is 1 the register advances one step, and when `ce` is 0 it holds its value. Fibonacci form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves, and bit 9 receives the feedback bit, the XOR of the current (pre-shift) bits 0, 2, 3 and 5 of `value`.

Example: After a reset `value` = 10'b0101011100; three advancing edges then give 10'b0010101110, 10'b1001010111, 10'b0100101011.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
