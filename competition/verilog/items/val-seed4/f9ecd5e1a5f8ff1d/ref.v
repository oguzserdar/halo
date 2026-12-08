module core_f21d40 (
    input [10:0] x,
    output [3:0] y
);
  assign y = x[5:2];
endmodule
