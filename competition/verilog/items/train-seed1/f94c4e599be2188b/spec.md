Write a synthesizable Verilog module named `path_3aacf2`.

Ports:
- input  [6:0]  a
- input  [6:0]  b
- output        ne
- output        gt

Behaviour (purely combinational): compare `a` and `b` as two's-complement signed 7-bit numbers. `ne` is 1 exactly when a is not equal to b. `gt` is 1 exactly when a is greater than b. Example: a = 7'b0111111, b = 7'b1010111 (63 and -41) gives ne = 1, gt = 1.
