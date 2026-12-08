module unit_d2c365 (
    input [8:0] word,
    input [1:0] field,
    output [8:0] out
);
  assign out = {word[8:6], field[1:0], word[3:0]};
endmodule
