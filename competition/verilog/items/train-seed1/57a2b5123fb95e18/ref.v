module engine_b01768 (
    input [3:0] x,
    input [3:0] y,
    output le,
    output gt
);
  wire [4:0] w_diff = {1'b0, x} - {1'b0, y};
  wire w_lt = w_diff[4];
  wire w_eq = (x == y);
  assign le = w_lt | w_eq;
  assign gt = !(w_lt | w_eq);
endmodule
