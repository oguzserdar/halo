module abs_diff8 (
  input  [7:0] a,
  input  [7:0] b,
  output [7:0] d,
  output a_lt_b
);
  assign a_lt_b = a < b;
  assign d = a_lt_b ? (b - a) : (a - b);
endmodule
