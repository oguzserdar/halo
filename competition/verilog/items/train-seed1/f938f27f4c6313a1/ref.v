module core_534f3b (
    input [5:0] a,
    input [5:0] b,
    output f_lt,
    output f_ge
);
  wire [6:0] w_diff = {a[5], a} - {b[5], b};
  wire w_lt = w_diff[6];
  wire w_eq = (a == b);
  assign f_lt = w_lt;
  assign f_ge = !w_lt;
endmodule
