module cell_a03c1c (
    input [3:0] x,
    input [3:0] z,
    output [3:0] gap
);
  wire [4:0] ax = {x[3], x};
  wire [4:0] bx = {z[3], z};
  wire [4:0] d = ax - bx;
  wire [4:0] m = d[4] ? (bx - ax) : d;
  assign gap = m[3:0];
endmodule
