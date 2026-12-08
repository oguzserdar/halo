module engine_b08eec (
    input [2:0] x,
    input [2:0] y,
    output is_ne,
    output is_le,
    output is_gt
);
  wire [3:0] w_diff = {1'b0, x} - {1'b0, y};
  wire w_lt = w_diff[3];
  wire w_eq = (x == y);
  assign is_ne = !w_eq;
  assign is_le = w_lt | w_eq;
  assign is_gt = !(w_lt | w_eq);
endmodule
