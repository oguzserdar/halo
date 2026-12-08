Write a synthesizable Verilog module named `stage_9b3116`.

Ports:
- input  [7:0]  p
- input  [7:0]  q
- output        is_ne
- output        is_lt

Behaviour (purely combinational): compare `p` and `q` as two's-complement signed 8-bit numbers. `is_ne` is 1 exactly when p is not equal to q. `is_lt` is 1 exactly when p is less than q. Example: p = 8'b00100101, q = 8'b10111111 (37 and -65) gives is_ne = 1, is_lt = 0.
