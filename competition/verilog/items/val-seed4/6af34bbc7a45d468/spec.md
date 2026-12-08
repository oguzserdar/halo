Write a synthesizable Verilog module named `block_9f6206`.

Ports:
- input  [12:0] dividend
- output [10:0] quot

Behaviour (purely combinational): `dividend` is a two's-complement signed number (-4096 to 4095). The quotient rounds toward zero and the remainder takes the sign of `dividend` (or is 0), so `dividend` = quotient * 6 + remainder; results are driven in two's complement. `quot` is the quotient of `dividend` divided by 6. Example: dividend = 13'd7248 (-944) gives quot = -157.
