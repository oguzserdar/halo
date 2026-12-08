module unit_c884f3 (
    input [2:0] a,
    input [2:0] b,
    output f_ne,
    output f_le,
    output f_gt
);
  wire [3:0] w_diff = {a[2], a} - {b[2], b};
  wire w_lt = w_diff[3];
  wire w_eq = (a == b);
  assign f_ne = !w_eq;
  assign f_le = w_lt | w_eq;
  assign f_gt = !(w_lt | w_eq);
endmodule
