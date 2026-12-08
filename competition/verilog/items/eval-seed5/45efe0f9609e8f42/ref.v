module unit_9d6bf0 (
    input [7:0] x,
    input [7:0] z,
    output [7:0] gap
);
  wire [8:0] ax = {1'b0, x};
  wire [8:0] bx = {1'b0, z};
  wire [8:0] d = ax - bx;
  wire [8:0] m = d[8] ? (bx - ax) : d;
  assign gap = m[7:0];
endmodule
