module logic_b6f5d2 (
    input [13:0] din,
    input [7:0] val,
    output [13:0] dout
);
  assign dout = {din[13:11], val[7:0], din[2:0]};
endmodule
