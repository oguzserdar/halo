module path_92140d (
    input [7:0] p,
    input [7:0] q,
    output is_eq,
    output is_le,
    output is_gt
);
  wire [8:0] w_diff = {p[7], p} - {q[7], q};
  wire w_lt = w_diff[8];
  wire w_eq = (p == q);
  assign is_eq = w_eq;
  assign is_le = w_lt | w_eq;
  assign is_gt = !(w_lt | w_eq);
endmodule
