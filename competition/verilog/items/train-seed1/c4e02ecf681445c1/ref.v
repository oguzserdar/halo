module path_c0dac5 (
    input [2:0] a,
    input [2:0] b,
    output ne,
    output le,
    output ge
);
  wire [3:0] w_diff = {a[2], a} - {b[2], b};
  wire w_lt = w_diff[3];
  wire w_eq = (a == b);
  assign ne = !w_eq;
  assign le = w_lt | w_eq;
  assign ge = !w_lt;
endmodule
