module block_0eef6c (
    input [7:0] din,
    output [4:0] div
);
  assign div = ($signed(din) / 8'sd10);
endmodule
