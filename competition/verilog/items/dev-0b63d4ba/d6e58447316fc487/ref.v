module unit_f7b4aa (
    input [5:0] x,
    input [5:0] z,
    output [5:0] gap
);
  wire [6:0] ax = {1'b0, x};
  wire [6:0] bx = {1'b0, z};
  wire [6:0] d = ax - bx;
  wire [6:0] m = d[6] ? (bx - ax) : d;
  assign gap = m[5:0];
endmodule
