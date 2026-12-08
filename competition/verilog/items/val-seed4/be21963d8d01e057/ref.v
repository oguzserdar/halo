module cell_ca3ee0 (
    input [14:0] word,
    input [1:0] field,
    output [14:0] out
);
  assign out = {word[14:13], field[1:0], word[10:0]};
endmodule
