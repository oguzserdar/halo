Write a synthesizable Verilog module named `logic_4cd6bc`.

Ports:
- input  [5:0]  p
- input  [5:0]  q
- output        less_eq
- output        greater
- output        greater_eq

Behaviour (purely combinational): compare `p` and `q` as two's-complement signed 6-bit numbers. `less_eq` is 1 exactly when p is less than or equal to q. `greater` is 1 exactly when p is greater than q. `greater_eq` is 1 exactly when p is greater than or equal to q. Example: p = 6'b101101, q = 6'b001001 (-19 and 9) gives less_eq = 1, greater = 0, greater_eq = 0.
