module engine_c1b26e (
    input [8:0] a,
    output [5:0] y
);
  assign y = ($signed(a) / 9'sd9);
endmodule
