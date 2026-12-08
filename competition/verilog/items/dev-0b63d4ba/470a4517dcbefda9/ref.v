module engine_2ad659 (
    input [6:0] a,
    input [6:0] b,
    output [6:0] y
);
  wire [7:0] ax = {a[6], a};
  wire [7:0] bx = {b[6], b};
  wire [7:0] d = ax - bx;
  wire [7:0] m = d[7] ? (bx - ax) : d;
  assign y = m[6:0];
endmodule
