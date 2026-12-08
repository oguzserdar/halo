module engine_474b81 (
    input [12:0] din,
    input [7:0] val,
    output [12:0] dout
);
  assign dout = {din[12:9], val[7:0], din[0:0]};
endmodule
