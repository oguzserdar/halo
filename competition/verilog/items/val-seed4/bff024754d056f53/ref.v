module core_4289dd (
    input [11:0] word,
    output [11:0] out
);
  assign out = {{9{word[4]}}, word[4:2]};
endmodule
