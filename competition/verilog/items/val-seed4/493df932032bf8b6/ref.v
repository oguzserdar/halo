module cell_d90d61 (
    input [14:0] din,
    output [4:0] dout
);
  assign dout = din[13:9];
endmodule
