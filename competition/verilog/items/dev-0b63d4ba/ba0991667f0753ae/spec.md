Write a synthesizable Verilog module named `logic_e889ff`.

Ports:
- input  [2:0]  x
- input  [2:0]  z
- output [2:0]  gap

Compute the distance between two two's-complement signed 3-bit operands: `gap` = |`x` - `z`|, computed exactly (no wrap-around) and output as an unsigned 3-bit value in the range 0..7. The operands range over -4..3. No clock. For example, x = -3 and z = 2 produce gap = 5.
