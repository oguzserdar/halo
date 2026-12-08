module block_9f6206 (
    input [12:0] dividend,
    output [10:0] quot
);
  assign quot = ($signed(dividend) / 13'sd6);
endmodule
