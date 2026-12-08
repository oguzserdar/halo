module block_c12c38 (
    input [5:0] a,
    input [5:0] b,
    output less,
    output less_eq
);
  wire [6:0] w_diff = {a[5], a} - {b[5], b};
  wire w_lt = w_diff[6];
  wire w_eq = (a == b);
  assign less = w_lt;
  assign less_eq = w_lt | w_eq;
endmodule
