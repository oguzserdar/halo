module core_776857 (
    input [9:0] a,
    input [9:0] b,
    output [9:0] y
);
  wire [10:0] ax = {a[9], a};
  wire [10:0] bx = {b[9], b};
  wire [10:0] d = ax - bx;
  wire [10:0] m = d[10] ? (bx - ax) : d;
  assign y = m[9:0];
endmodule
