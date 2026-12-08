module block_e94f9e (
    input [5:0] x,
    input [5:0] y,
    output lt,
    output le,
    output ge
);
  wire [6:0] w_diff = {1'b0, x} - {1'b0, y};
  wire w_lt = w_diff[6];
  wire w_eq = (x == y);
  assign lt = w_lt;
  assign le = w_lt | w_eq;
  assign ge = !w_lt;
endmodule
