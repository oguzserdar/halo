module core_760c1b (
    input [8:0] x,
    input [8:0] z,
    output [8:0] gap
);
  wire [9:0] ax = {x[8], x};
  wire [9:0] bx = {z[8], z};
  wire [9:0] d = ax - bx;
  wire [9:0] m = d[9] ? (bx - ax) : d;
  assign gap = m[8:0];
endmodule
