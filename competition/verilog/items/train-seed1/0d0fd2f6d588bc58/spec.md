Write a synthesizable Verilog module named `stage_45deaf`.

Ports:
- input  [4:0]  p
- input  [4:0]  q
- output        is_eq
- output        is_lt
- output        is_le

Behaviour (purely combinational): compare `p` and `q` as unsigned 5-bit numbers. `is_eq` is 1 exactly when p is equal to q. `is_lt` is 1 exactly when p is less than q. `is_le` is 1 exactly when p is less than or equal to q. Example: p = 5'b01101, q = 5'b11111 (13 and 31) gives is_eq = 0, is_lt = 1, is_le = 1.
