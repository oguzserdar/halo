Write a synthesizable Verilog module named `bin_to_thermo4`.

Ports:
- input  [3:0]  b
- output [14:0] t

Behaviour (purely combinational): `t` is the thermometer code of `b`: bit t[i] is 1 exactly when i < b. So b = 0 gives all zeros, b = 3 gives 15'b000_0000_0000_0111, and b = 15 gives all ones.
