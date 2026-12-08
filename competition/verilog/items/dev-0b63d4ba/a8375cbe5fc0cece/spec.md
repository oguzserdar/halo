Write a synthesizable Verilog module named `engine_425abe`.

Ports:
- input  [21:0] a
- output [21:0] y

Behaviour (purely combinational): `y` is the reflected binary Gray code of the unsigned binary number `a`: bit 21 of `y` equals bit 21 of `a`, and for every i from 0 to 20, `y[i]` = `a[i]` XOR `a[i+1]` (equivalently y = a ^ (a >> 1)). Example: a = 22'b0101110110110110100001 gives y = 22'b0111001101101101110001.
