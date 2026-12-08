Write a synthesizable Verilog module named `path_27b613`.

Ports:
- input        clk
- input         reset
- input         enable
- output [7:0]  state

Sequential circuit (rising edge of `clk`, all controls synchronous). `state` is a 8-bit register used as a linear-feedback shift register. Fibonacci form, shifting left: on an advancing edge every bit moves one place towards the MSB (bit i takes the old bit i-1), the old bit 7 leaves, and bit 0 receives the feedback bit, the XOR of the current (pre-shift) bits 4 and 7 of `state`. `reset` is a synchronous reset, active high: on an edge where it is active, `state` becomes 8'd91. When `enable` is 0 (and no reset is active), `state` keeps its value.

After a reset `state` = 8'b01011011; three advancing edges then give 8'b10110111, 8'b01101110, 8'b11011100.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
