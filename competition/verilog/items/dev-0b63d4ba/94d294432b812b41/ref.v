module cell_3d3e1e (
    input [10:0] lhs,
    input [10:0] rhs,
    output [10:0] diff
);
  wire [11:0] ax = {lhs[10], lhs};
  wire [11:0] bx = {rhs[10], rhs};
  wire [11:0] d = ax - bx;
  wire [11:0] m = d[11] ? (bx - ax) : d;
  assign diff = m[10:0];
endmodule
