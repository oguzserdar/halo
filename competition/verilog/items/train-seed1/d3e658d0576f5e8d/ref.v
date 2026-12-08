module path_4c9eb0 (
    input [5:0] a,
    input [5:0] b,
    output eq,
    output le,
    output ge
);
  wire [6:0] w_diff = {a[5], a} - {b[5], b};
  wire w_lt = w_diff[6];
  wire w_eq = (a == b);
  assign eq = w_eq;
  assign le = w_lt | w_eq;
  assign ge = !w_lt;
endmodule
