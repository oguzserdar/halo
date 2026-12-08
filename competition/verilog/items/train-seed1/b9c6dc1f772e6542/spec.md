Write a synthesizable Verilog module named `cell_9ef495`.

Ports:
- input        clk
- input         rst_n
- input         en
- input         load
- input  [3:0]  din
- output [3:0]  q

Behaviour: a 4-bit linear-feedback shift register whose state is the output `q`. All changes happen on the rising edge of `clk`. `rst_n` is a synchronous reset, active low: on an edge where it is active, `q` becomes 4'd7. Else, when `load` is 1, `q` is loaded with `din` (regardless of `en`). Otherwise, when `en` is 1 the register advances one step, and when `en` is 0 it holds its value. Fibonacci form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 3 leaves, and bit 0 receives the feedback bit, the XOR of the current (pre-shift) bits 1, 2 and 3 of `q`.

Example: After a reset `q` = 4'b0111; three advancing edges then give 4'b1110, 4'b1101, 4'b1010.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
