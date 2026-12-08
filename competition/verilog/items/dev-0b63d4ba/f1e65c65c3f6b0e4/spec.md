Write a synthesizable Verilog module named `core_760c1b`.

Ports:
- input  [8:0]  x
- input  [8:0]  z
- output [8:0]  gap

Compute the distance between two two's-complement signed 9-bit operands: `gap` = |`x` - `z`|, computed exactly (no wrap-around) and output as an unsigned 9-bit value in the range 0..511. The operands range over -256..255. No clock. For example, x = -135 and z = 211 produce gap = 346.
