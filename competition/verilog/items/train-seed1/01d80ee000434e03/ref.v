module block_db480c (
    input [6:0] din,
    input [2:0] sh,
    output [6:0] dout
);
  wire [2:0] r = (sh >= 3'd7) ? sh - 3'd7 : sh;
  wire [13:0] d = {din, din} >> r;
  assign dout = d[6:0];
endmodule
