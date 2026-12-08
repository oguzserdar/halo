module unit_a3d1fa (
    input [14:0] din,
    output [14:0] dout
);
  assign dout = {{9{din[12]}}, din[12:7]};
endmodule
