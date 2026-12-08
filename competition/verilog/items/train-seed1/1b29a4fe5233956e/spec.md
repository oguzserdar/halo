Write a synthesizable Verilog module named `core_6ff534`.

Ports:
- input  [4:0]  a
- output [2:0]  q
- output        z

Behaviour (purely combinational): `q` is the bit index (0 = least significant) of the least significant 1 bit of `a`, from 0 to 4. When `a` is 0 there is no such bit and the result is 0. Also drive `z` with 1 when `a` is 0 (every bit clear), and 0 otherwise. Example: a = 5'b11010 gives q = 1.
