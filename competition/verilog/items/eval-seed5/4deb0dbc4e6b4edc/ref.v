module block_cdc593 (
    input [9:0] lhs,
    input [9:0] rhs,
    output [9:0] diff
);
  wire [10:0] ax = {1'b0, lhs};
  wire [10:0] bx = {1'b0, rhs};
  wire [10:0] d = ax - bx;
  wire [10:0] m = d[10] ? (bx - ax) : d;
  assign diff = m[9:0];
endmodule
