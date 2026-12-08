Write a synthesizable Verilog module named `block_b103bc`.

Ports:
- input  [8:0]  data
- output [3:0]  pos

Behaviour (purely combinational): `pos` is the bit index (0 = least significant) of the most significant 1 bit of `data`, from 0 to 8. When `data` is 0 there is no such bit and the result is 0. Example: data = 9'b000000011 gives pos = 1.
