Write a synthesizable Verilog module named `logic_429be4`.

Ports:
- input  [11:0] a
- input  [11:0] b
- output [11:0] y

Compute the distance between two two's-complement signed 12-bit operands: `y` = |`a` - `b`|, computed exactly (no wrap-around) and output as an unsigned 12-bit value in the range 0..4095. The operands range over -2048..2047. No clock. For example, a = -1569 and b = 432 produce y = 2001.
