module block_e0bc52 (
    input [6:0] dividend,
    output [3:0] rem
);
  assign rem = (dividend % 7'd12);
endmodule
