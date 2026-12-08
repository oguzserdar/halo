module core_f66077 (
    input [15:0] word,
    input [12:0] field,
    output [15:0] out
);
  assign out = {word[15:14], field[12:0], word[0:0]};
endmodule
