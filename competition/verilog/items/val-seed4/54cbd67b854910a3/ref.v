module core_da63be (
    input [13:0] x,
    output [10:0] q
);
  assign q = ($signed(x) / 14'sd10);
endmodule
