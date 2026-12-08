module logic_b85c59 (
    input [2:0] x,
    input [2:0] z,
    output [2:0] gap
);
  wire [3:0] ax = {1'b0, x};
  wire [3:0] bx = {1'b0, z};
  wire [3:0] d = ax - bx;
  wire [3:0] m = d[3] ? (bx - ax) : d;
  assign gap = m[2:0];
endmodule
