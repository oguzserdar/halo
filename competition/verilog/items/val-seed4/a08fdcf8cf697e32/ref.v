module unit_e70e07 (
    input [11:0] x,
    output [3:0] r
);
  assign r = ($signed(x) % 12'sd5);
endmodule
