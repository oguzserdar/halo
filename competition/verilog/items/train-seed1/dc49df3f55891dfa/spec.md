Write a synthesizable Verilog module named `stage_6952c3`.

Ports:
- input  [2:0]  code
- output [6:0]  level

Behaviour (purely combinational): `level` is the thermometer code of the unsigned value `code`: its lowest `code` bits are 1 and the remaining bits are 0, so bit i of `level` is 1 exactly when code > i (i = 0 to 6). Example: code = 6 gives level = 7'b0111111.
