module cell_eb1c3b (
    input [9:0] din,
    input [4:0] val,
    output [9:0] dout
);
  assign dout = {din[9:9], val[4:0], din[3:0]};
endmodule
