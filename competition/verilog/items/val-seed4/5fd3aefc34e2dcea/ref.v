module unit_202daa (
    input [12:0] dividend,
    output [3:0] rem
);
  assign rem = (dividend % 13'd10);
endmodule
