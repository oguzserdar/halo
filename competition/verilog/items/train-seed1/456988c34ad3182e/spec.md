Write a synthesizable Verilog module named `logic_39d85b`.

Ports:
- input        clk
- input         srst_n
- input         step
- output [6:0]  out

Behaviour: a 7-bit linear-feedback shift register whose state is the output `out`. All changes happen on the rising edge of `clk`. `srst_n` is a synchronous reset, active low: on an edge where it is active, `out` becomes 7'd34. Otherwise, when `step` is 1 the register advances one step, and when `step` is 0 it holds its value. Fibonacci form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 6 leaves, and bit 0 receives the feedback bit, the XOR of the current (pre-shift) bits 5 and 6 of `out`.

Example: After a reset `out` = 7'b0100010; three advancing edges then give 7'b1000101, 7'b0001011, 7'b0010110.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
