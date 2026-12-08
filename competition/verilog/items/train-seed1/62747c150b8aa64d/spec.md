Write a synthesizable Verilog module named `engine_fe5950`.

Ports:
- input  [3:0]  p
- input  [3:0]  q
- output        f_eq
- output        f_ge

Behaviour (purely combinational): compare `p` and `q` as two's-complement signed 4-bit numbers. `f_eq` is 1 exactly when p is equal to q. `f_ge` is 1 exactly when p is greater than or equal to q. Example: p = 4'b0011, q = 4'b1110 (3 and -2) gives f_eq = 0, f_ge = 1.
