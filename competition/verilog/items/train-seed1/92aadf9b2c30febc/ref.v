module engine_cc85c1 (
    input [7:0] din,
    input [2:0] sh,
    output [7:0] dout
);
  wire [2:0] r = sh;
  wire [15:0] d = {din, din} << r;
  assign dout = d[15:8];
endmodule
