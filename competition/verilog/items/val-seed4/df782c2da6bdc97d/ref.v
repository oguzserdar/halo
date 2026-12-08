module cell_231125 (
    input [15:0] a,
    output [8:0] q
);
  assign q = a[10:2];
endmodule
