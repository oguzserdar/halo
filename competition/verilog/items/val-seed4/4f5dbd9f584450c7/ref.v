module block_60d467 (
    input [13:0] din,
    input [1:0] val,
    output [13:0] dout
);
  assign dout = {din[13:4], val[1:0], din[1:0]};
endmodule
