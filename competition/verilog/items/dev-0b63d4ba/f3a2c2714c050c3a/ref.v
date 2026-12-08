module cell_d8d570 (
    input [4:0] code_in,
    output [4:0] code_out
);
  assign code_out = {
    (code_in[4]),
    (code_in[3] ^ code_in[4]),
    (code_in[2] ^ code_in[3]),
    (code_in[1] ^ code_in[2]),
    (code_in[0] ^ code_in[1])
  };
endmodule
