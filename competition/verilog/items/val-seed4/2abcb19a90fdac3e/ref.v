module core_dbbb59 (
    input [13:0] din,
    output [2:0] dout
);
  assign dout = din[3:1];
endmodule
