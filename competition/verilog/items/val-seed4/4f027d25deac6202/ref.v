module stage_1c3762 (
    input [5:0] a,
    output [3:0] y,
    output [3:0] m
);
  assign y = ($signed(a) / 6'sd7);
  assign m = ($signed(a) % 6'sd7);
endmodule
