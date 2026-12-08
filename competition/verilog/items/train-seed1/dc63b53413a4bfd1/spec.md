Write a synthesizable Verilog module named `logic_9c26c9`.

Ports:
- input  [5:0]  a
- input  [5:0]  b
- output        is_eq
- output        is_ne
- output        is_le

Behaviour (purely combinational): compare `a` and `b` as unsigned 6-bit numbers. `is_eq` is 1 exactly when a is equal to b. `is_ne` is 1 exactly when a is not equal to b. `is_le` is 1 exactly when a is less than or equal to b. Example: a = 6'b110010, b = 6'b011001 (50 and 25) gives is_eq = 0, is_ne = 1, is_le = 0.
