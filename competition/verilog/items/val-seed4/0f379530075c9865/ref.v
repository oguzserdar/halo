module unit_f9d30a (
    input [13:0] a,
    output [12:0] y
);
  assign y = ($signed(a) / 14'sd3);
endmodule
