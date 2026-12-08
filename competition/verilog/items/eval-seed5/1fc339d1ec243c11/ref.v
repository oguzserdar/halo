module stage_501843 (
    input [6:0] code_in,
    output [6:0] code_out
);
  assign code_out = {
    (code_in[6]),
    (code_in[5] ^ code_in[6]),
    (code_in[4] ^ code_in[5]),
    (code_in[3] ^ code_in[4]),
    (code_in[2] ^ code_in[3]),
    (code_in[1] ^ code_in[2]),
    (code_in[0] ^ code_in[1])
  };
endmodule
