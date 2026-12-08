module engine_535216 (
    input [13:0] din,
    output [13:0] dout
);
  assign dout = {{4{din[11]}}, din[11:2]};
endmodule
