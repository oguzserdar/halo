module block_81ac41 (
    input [7:0] a,
    input [7:0] b,
    output f_eq,
    output f_le,
    output f_ge
);
  wire [8:0] w_diff = {a[7], a} - {b[7], b};
  wire w_lt = w_diff[8];
  wire w_eq = (a == b);
  assign f_eq = w_eq;
  assign f_le = w_lt | w_eq;
  assign f_ge = !w_lt;
endmodule
