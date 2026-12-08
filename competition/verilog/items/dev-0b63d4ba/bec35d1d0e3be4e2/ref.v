module cell_0bc76c (
    input [4:0] lhs,
    input [4:0] rhs,
    output [4:0] diff
);
  wire [5:0] ax = {1'b0, lhs};
  wire [5:0] bx = {1'b0, rhs};
  wire [5:0] d = ax - bx;
  wire [5:0] m = d[5] ? (bx - ax) : d;
  assign diff = m[4:0];
endmodule
