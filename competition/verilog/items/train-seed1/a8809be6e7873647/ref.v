module unit_ed565f (
    input [6:0] a,
    input [6:0] b,
    output is_ne,
    output is_le,
    output is_gt
);
  wire [7:0] w_diff = {1'b0, a} - {1'b0, b};
  wire w_lt = w_diff[7];
  wire w_eq = (a == b);
  assign is_ne = !w_eq;
  assign is_le = w_lt | w_eq;
  assign is_gt = !(w_lt | w_eq);
endmodule
