Write a synthesizable Verilog module named `logic_9ff708`.

Ports:
- input        clk
- input         rst_n
- input         en
- output [7:0]  q

Sequential circuit (rising edge of `clk`, all controls synchronous). `q` is a 8-bit register used as a linear-feedback shift register. Fibonacci form, shifting right: on an advancing edge every bit moves one place towards the LSB (bit i takes the old bit i+1), the old bit 0 leaves, and bit 7 receives the feedback bit, the XOR of the current (pre-shift) bits 0, 1 and 2 of `q`. `rst_n` is a synchronous reset, active low: on an edge where it is active, `q` becomes 8'd56. When `en` is 0 (and no reset is active), `q` keeps its value.

After a reset `q` = 8'b00111000; three advancing edges then give 8'b00011100, 8'b10001110, 8'b01000111.

Every output depends only on the state after the latest rising edge of `clk`: it does not change between edges, whatever the inputs do.
