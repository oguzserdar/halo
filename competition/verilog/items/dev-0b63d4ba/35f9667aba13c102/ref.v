module logic_429be4 (
    input [11:0] a,
    input [11:0] b,
    output [11:0] y
);
  wire [12:0] ax = {a[11], a};
  wire [12:0] bx = {b[11], b};
  wire [12:0] d = ax - bx;
  wire [12:0] m = d[12] ? (bx - ax) : d;
  assign y = m[11:0];
endmodule
