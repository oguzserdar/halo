module cell_bcac14 (
    input [10:0] dividend,
    output [4:0] rem
);
  assign rem = ($signed(dividend) % 11'sd11);
endmodule
