module unit_c1d92a (
    input [11:0] a,
    input [11:0] b,
    output [11:0] y
);
  wire [12:0] ax = {1'b0, a};
  wire [12:0] bx = {1'b0, b};
  wire [12:0] d = ax - bx;
  wire [12:0] m = d[12] ? (bx - ax) : d;
  assign y = m[11:0];
endmodule
