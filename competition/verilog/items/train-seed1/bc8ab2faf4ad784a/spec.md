Write a synthesizable Verilog module named `logic_9559eb`.

Ports:
- input  [5:0]  lhs
- input  [5:0]  rhs
- output        f_eq
- output        f_gt

Behaviour (purely combinational): compare `lhs` and `rhs` as unsigned 6-bit numbers. `f_eq` is 1 exactly when lhs is equal to rhs. `f_gt` is 1 exactly when lhs is greater than rhs. Example: lhs = 6'b110110, rhs = 6'b011011 (54 and 27) gives f_eq = 0, f_gt = 1.
