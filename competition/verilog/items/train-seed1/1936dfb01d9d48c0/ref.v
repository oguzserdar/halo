module block_c29de1 (
    input [7:0] x,
    input [2:0] s,
    output [7:0] y
);
  wire [2:0] r = s;
  wire [15:0] d = {x, x} >> r;
  assign y = d[7:0];
endmodule
