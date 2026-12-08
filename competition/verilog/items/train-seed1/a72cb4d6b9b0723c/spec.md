Write a synthesizable Verilog module named `unit_79b816`.

Ports:
- input  [2:0]  a
- input  [2:0]  b
- output        is_le
- output        is_ge

Both inputs are 3-bit unsigned values. There is no clock; each output is a single bit that is 1 when its relation holds and 0 otherwise. `is_le` is 1 exactly when a is less than or equal to b. `is_ge` is 1 exactly when a is greater than or equal to b. For instance, a = 3'b101 (5) and b = 3'b000 (0) produce is_le = 0, is_ge = 1.
