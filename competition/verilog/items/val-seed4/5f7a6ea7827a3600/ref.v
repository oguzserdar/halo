module cell_b0dece (
    input [12:0] word,
    output [12:0] out
);
  assign out = {{4{word[11]}}, word[11:3]};
endmodule
