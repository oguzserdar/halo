Write a synthesizable Verilog module named `path_5d38cb`.

Ports:
- input        clk
- input         rst
- input         en
- output [6:0]  q

Sequential circuit (rising edge of `clk`, all controls synchronous). `q` is a 7-bit register used as a linear-feedback shift register. Fibonacci form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 6 leaves, and bit 0 receives the feedback bit, the XOR of the current (pre-shift) bits 1 and 6 of `q`. `rst` is a synchronous reset, active high: on an edge where it is active, `q` becomes 7'd81. When `en` is 0 (and no reset is active), `q` keeps its value.

After a reset `q` = 7'b1010001; three advancing edges then give 7'b0100011, 7'b1000111, 7'b0001110.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
