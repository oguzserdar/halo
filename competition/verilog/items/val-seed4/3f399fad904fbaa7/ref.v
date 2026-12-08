module logic_7773fe (
    input [5:0] dividend,
    output [4:0] rem
);
  assign rem = ($signed(dividend) % 6'sd11);
endmodule
