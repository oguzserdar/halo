module block_26bc58 (
    input [7:0] din,
    input [2:0] sh,
    output [7:0] dout
);
  wire [2:0] r = sh;
  wire [15:0] d = {din, {8{1'b0}}} << r;
  assign dout = d[15:8];
endmodule
