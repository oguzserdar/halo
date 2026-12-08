module core_9927f0 (
    input [7:0] din,
    input [1:0] val,
    output [7:0] dout
);
  assign dout = {din[7:7], val[1:0], din[4:0]};
endmodule
