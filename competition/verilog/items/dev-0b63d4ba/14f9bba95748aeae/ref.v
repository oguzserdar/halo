module block_f8c6ee (
    input [6:0] lhs,
    input [6:0] rhs,
    output [6:0] diff
);
  wire [7:0] ax = {1'b0, lhs};
  wire [7:0] bx = {1'b0, rhs};
  wire [7:0] d = ax - bx;
  wire [7:0] m = d[7] ? (bx - ax) : d;
  assign diff = m[6:0];
endmodule
