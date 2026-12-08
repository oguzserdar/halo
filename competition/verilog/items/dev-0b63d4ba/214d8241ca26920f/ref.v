module core_21dc6f (
    input [29:0] code_in,
    output [29:0] code_out
);
  assign code_out = {
    (code_in[29]),
    (code_in[28] ^ code_in[29]),
    (code_in[27] ^ code_in[28]),
    (code_in[26] ^ code_in[27]),
    (code_in[25] ^ code_in[26]),
    (code_in[24] ^ code_in[25]),
    (code_in[23] ^ code_in[24]),
    (code_in[22] ^ code_in[23]),
    (code_in[21] ^ code_in[22]),
    (code_in[20] ^ code_in[21]),
    (code_in[19] ^ code_in[20]),
    (code_in[18] ^ code_in[19]),
    (code_in[17] ^ code_in[18]),
    (code_in[16] ^ code_in[17]),
    (code_in[15] ^ code_in[16]),
    (code_in[14] ^ code_in[15]),
    (code_in[13] ^ code_in[14]),
    (code_in[12] ^ code_in[13]),
    (code_in[11] ^ code_in[12]),
    (code_in[10] ^ code_in[11]),
    (code_in[9] ^ code_in[10]),
    (code_in[8] ^ code_in[9]),
    (code_in[7] ^ code_in[8]),
    (code_in[6] ^ code_in[7]),
    (code_in[5] ^ code_in[6]),
    (code_in[4] ^ code_in[5]),
    (code_in[3] ^ code_in[4]),
    (code_in[2] ^ code_in[3]),
    (code_in[1] ^ code_in[2]),
    (code_in[0] ^ code_in[1])
  };
endmodule
