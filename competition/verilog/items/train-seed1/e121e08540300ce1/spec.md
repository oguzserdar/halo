Write a synthesizable Verilog module named `core_ced03a`.

Ports:
- input        clk
- input         reset
- input         enable
- input         ld
- input  [9:0]  data
- output [9:0]  state

Behaviour: a 10-bit linear-feedback shift register whose state is the output `state`. All changes happen on the rising edge of `clk`. `reset` is a synchronous reset, active high: on an edge where it is active, `state` becomes 10'd515. Else, when `ld` is 1, `state` is loaded with `data` (regardless of `enable`). Otherwise, when `enable` is 1 the register advances one step, and when `enable` is 0 it holds its value. Fibonacci form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 9 leaves, and bit 0 receives the feedback bit, the XOR of the current (pre-shift) bits 7, 8 and 9 of `state`.

Example: After a reset `state` = 10'b1000000011; three advancing edges then give 10'b0000000111, 10'b0000001110, 10'b0000011100.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
