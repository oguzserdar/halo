module core_930847 (
    input [3:0] lhs,
    input [3:0] rhs,
    output [3:0] diff
);
  wire [4:0] ax = {1'b0, lhs};
  wire [4:0] bx = {1'b0, rhs};
  wire [4:0] d = ax - bx;
  wire [4:0] m = d[4] ? (bx - ax) : d;
  assign diff = m[3:0];
endmodule
