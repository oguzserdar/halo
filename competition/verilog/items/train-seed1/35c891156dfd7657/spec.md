Write a synthesizable Verilog module named `stage_d8bac5`.

Ports:
- input        clk
- input         rst
- input         en
- output [7:0]  q

Sequential circuit (rising edge of `clk`, all controls synchronous). `q` is a 8-bit register used as a linear-feedback shift register. Fibonacci form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 7 leaves, and bit 0 receives the feedback bit, the XOR of the current (pre-shift) bits 4 and 7 of `q`. `rst` is a synchronous reset, active high: on an edge where it is active, `q` becomes 8'd241. When `en` is 0 (and no reset is active), `q` keeps its value.

After a reset `q` = 8'b11110001; three advancing edges then give 8'b11100010, 8'b11000101, 8'b10001011.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
