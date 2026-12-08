Write a synthesizable Verilog module named `unit_862811`.

Ports:
- input        clk
- input         clr
- input         ce
- input         wr
- input  [8:0]  d
- output [8:0]  value

Behaviour: a 9-bit linear-feedback shift register whose state is the output `value`. All changes happen on the rising edge of `clk`. `clr` is a synchronous reset, active high: on an edge where it is active, `value` becomes 9'd237. Else, when `wr` is 1, `value` is loaded with `d` (regardless of `ce`). Otherwise, when `ce` is 1 the register advances one step, and when `ce` is 0 it holds its value. Fibonacci form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 8 leaves, and bit 0 receives the feedback bit, the XOR of the current (pre-shift) bits 6 and 8 of `value`.

Example: After a reset `value` = 9'b011101101; three advancing edges then give 9'b111011011, 9'b110110110, 9'b101101101.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
