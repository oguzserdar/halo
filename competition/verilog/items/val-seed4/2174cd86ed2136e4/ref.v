module logic_bf35e9 (
    input [13:0] x,
    output [4:0] r
);
  assign r = ($signed(x) % 14'sd11);
endmodule
