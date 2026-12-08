module stage_b655e4 (
    input [4:0] x,
    input [2:0] s,
    output [4:0] y
);
  wire [2:0] r = s;
  wire [14:0] d = {{10{x[4]}}, x} >> r;
  assign y = d[4:0];
endmodule
