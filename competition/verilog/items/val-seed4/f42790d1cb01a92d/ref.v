module logic_c10bc9 (
    input [8:0] word,
    input [4:0] field,
    output [8:0] out
);
  assign out = {word[8:7], field[4:0], word[1:0]};
endmodule
