module logic_c9159d (
    input [10:0] lhs,
    input [10:0] rhs,
    output [10:0] diff
);
  wire [11:0] ax = {1'b0, lhs};
  wire [11:0] bx = {1'b0, rhs};
  wire [11:0] d = ax - bx;
  wire [11:0] m = d[11] ? (bx - ax) : d;
  assign diff = m[10:0];
endmodule
