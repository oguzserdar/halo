module logic_4c04e0 (
    input [13:0] word,
    input [1:0] field,
    output [13:0] out
);
  assign out = {word[13:5], field[1:0], word[2:0]};
endmodule
