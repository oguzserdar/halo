Write a synthesizable Verilog module named `engine_b0b00b`.

Ports:
- input        clk
- input         srst
- input         step
- input         set
- input  [8:0]  init
- output [8:0]  out

Behaviour: a 9-bit linear-feedback shift register whose state is the output `out`. All changes happen on the rising edge of `clk`. `srst` is a synchronous reset, active high: on an edge where it is active, `out` becomes 9'd170. Else, when `set` is 1, `out` is loaded with `init` (regardless of `step`). Otherwise, when `step` is 1 the register advances one step, and when `step` is 0 it holds its value. Fibonacci form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 8 leaves, and bit 0 receives the feedback bit, the XOR of the current (pre-shift) bits 1, 2, 5 and 8 of `out`.

Example: After a reset `out` = 9'b010101010; three advancing edges then give 9'b101010100, 9'b010101000, 9'b101010001.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
