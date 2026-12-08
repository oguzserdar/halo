module cell_397e52 (
    input [9:0] din,
    output [9:0] dout
);
  assign dout = {{6{din[7]}}, din[7:4]};
endmodule
