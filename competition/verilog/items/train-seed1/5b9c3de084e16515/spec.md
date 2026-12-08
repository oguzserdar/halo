Write a synthesizable Verilog module named `block_2a7bc9`.

Ports:
- input  [5:0]  p
- input  [5:0]  q
- output        ne
- output        le
- output        gt

Both inputs are 6-bit unsigned values. There is no clock; each output is a single bit that is 1 when its relation holds and 0 otherwise. `ne` is 1 exactly when p is not equal to q. `le` is 1 exactly when p is less than or equal to q. `gt` is 1 exactly when p is greater than q. For instance, p = 6'b000111 (7) and q = 6'b111001 (57) produce ne = 1, le = 1, gt = 0.
