module core_1618fe (
    input [8:0] a,
    output [5:0] y,
    output [4:0] m
);
  assign y = ($signed(a) / 9'sd11);
  assign m = ($signed(a) % 9'sd11);
endmodule
