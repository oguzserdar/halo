Write a synthesizable Verilog module named `sat_add_u8`.

Ports:
- input  [7:0] a
- input  [7:0] b
- output [7:0] s
- output       ovf

Behaviour (purely combinational), with `a` and `b` unsigned:
- When a + b <= 255, s = a + b and ovf = 0.
- When a + b > 255, the sum saturates: s = 8'hFF and ovf = 1.
