module unit_c0e4e6 (
    input [11:0] dividend,
    output [2:0] rem
);
  assign rem = (dividend % 12'd7);
endmodule
