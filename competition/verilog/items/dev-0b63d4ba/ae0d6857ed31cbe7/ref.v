module stage_d55286 (
    input [8:0] a,
    input [8:0] b,
    output [8:0] y
);
  wire [9:0] ax = {1'b0, a};
  wire [9:0] bx = {1'b0, b};
  wire [9:0] d = ax - bx;
  wire [9:0] m = d[9] ? (bx - ax) : d;
  assign y = m[8:0];
endmodule
