Write a synthesizable Verilog module named `block_231bab`.

Ports:
- input        clk
- input         reset_n
- input         enable
- input         ld
- input  [5:0]  data
- output [5:0]  state

Behaviour: a 6-bit linear-feedback shift register whose state is the output `state`. All changes happen on the rising edge of `clk`. `reset_n` is a synchronous reset, active low: on an edge where it is active, `state` becomes 6'd12. Else, when `ld` is 1, `state` is loaded with `data` (regardless of `enable`). Otherwise, when `enable` is 1 the register advances one step, and when `enable` is 0 it holds its value. Fibonacci form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves, and bit 5 receives the feedback bit, the XOR of the current (pre-shift) bits 0 and 3 of `state`.

Example: After a reset `state` = 6'b001100; three advancing edges then give 6'b100110, 6'b010011, 6'b101001.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
