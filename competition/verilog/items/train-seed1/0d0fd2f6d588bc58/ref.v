module stage_45deaf (
    input [4:0] p,
    input [4:0] q,
    output is_eq,
    output is_lt,
    output is_le
);
  wire [5:0] w_diff = {1'b0, p} - {1'b0, q};
  wire w_lt = w_diff[5];
  wire w_eq = (p == q);
  assign is_eq = w_eq;
  assign is_lt = w_lt;
  assign is_le = w_lt | w_eq;
endmodule
