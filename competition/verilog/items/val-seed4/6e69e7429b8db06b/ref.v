module stage_b989f9 (
    input [7:0] word,
    input [4:0] field,
    output [7:0] out
);
  assign out = {word[7:7], field[4:0], word[1:0]};
endmodule
