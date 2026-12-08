Write a synthesizable Verilog module named `path_92140d`.

Ports:
- input  [7:0]  p
- input  [7:0]  q
- output        is_eq
- output        is_le
- output        is_gt

Both inputs are 8-bit two's-complement signed values. There is no clock; each output is a single bit that is 1 when its relation holds and 0 otherwise. `is_eq` is 1 exactly when p is equal to q. `is_le` is 1 exactly when p is less than or equal to q. `is_gt` is 1 exactly when p is greater than q. For instance, p = 8'b10110011 (-77) and q = 8'b00010011 (19) produce is_eq = 0, is_le = 1, is_gt = 0.
