module path_4e47fd (
    input [5:0] dividend,
    output [2:0] quot,
    output [4:0] rem
);
  assign quot = ($signed(dividend) / 6'sd10);
  assign rem = ($signed(dividend) % 6'sd10);
endmodule
