module core_52a515 (
    input [6:0] a,
    input [6:0] b,
    output is_le,
    output is_gt,
    output is_ge
);
  wire [7:0] w_diff = {a[6], a} - {b[6], b};
  wire w_lt = w_diff[7];
  wire w_eq = (a == b);
  assign is_le = w_lt | w_eq;
  assign is_gt = !(w_lt | w_eq);
  assign is_ge = !w_lt;
endmodule
