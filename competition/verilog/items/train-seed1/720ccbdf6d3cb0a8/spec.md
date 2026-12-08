Write a synthesizable Verilog module named `unit_42dc75`.

Ports:
- input  [6:0]  a
- input  [6:0]  b
- output        eq
- output        le
- output        gt

Both inputs are 7-bit unsigned values. There is no clock; each output is a single bit that is 1 when its relation holds and 0 otherwise. `eq` is 1 exactly when a is equal to b. `le` is 1 exactly when a is less than or equal to b. `gt` is 1 exactly when a is greater than b. For instance, a = 7'b0010111 (23) and b = 7'b1000110 (70) produce eq = 0, le = 1, gt = 0.
