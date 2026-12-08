module stage_9b3116 (
    input [7:0] p,
    input [7:0] q,
    output is_ne,
    output is_lt
);
  wire [8:0] w_diff = {p[7], p} - {q[7], q};
  wire w_lt = w_diff[8];
  wire w_eq = (p == q);
  assign is_ne = !w_eq;
  assign is_lt = w_lt;
endmodule
