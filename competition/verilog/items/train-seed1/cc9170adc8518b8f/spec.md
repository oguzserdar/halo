Write a synthesizable Verilog module named `unit_6d5640`.

Ports:
- input  [3:0]  data
- output [1:0]  pos

Behaviour (purely combinational): `pos` is the bit index (0 = least significant) of the most significant 1 bit of `data`, from 0 to 3. When `data` is 0 there is no such bit and the result is 0. Example: data = 4'b0011 gives pos = 1.
