module core_0116c8 (
    input [30:0] c_in,
    output [25:0] d_out,
    output se
);
  wire [4:0] s;
  assign s[0] = c_in[30] ^ c_in[28] ^ c_in[26] ^ c_in[24] ^ c_in[22] ^ c_in[20] ^ c_in[18] ^ c_in[16] ^ c_in[14] ^ c_in[12] ^ c_in[10] ^ c_in[8] ^ c_in[6] ^ c_in[4] ^ c_in[2] ^ c_in[0];
  assign s[1] = c_in[29] ^ c_in[28] ^ c_in[25] ^ c_in[24] ^ c_in[21] ^ c_in[20] ^ c_in[17] ^ c_in[16] ^ c_in[13] ^ c_in[12] ^ c_in[9] ^ c_in[8] ^ c_in[5] ^ c_in[4] ^ c_in[1] ^ c_in[0];
  assign s[2] = c_in[27] ^ c_in[26] ^ c_in[25] ^ c_in[24] ^ c_in[19] ^ c_in[18] ^ c_in[17] ^ c_in[16] ^ c_in[11] ^ c_in[10] ^ c_in[9] ^ c_in[8] ^ c_in[3] ^ c_in[2] ^ c_in[1] ^ c_in[0];
  assign s[3] = c_in[23] ^ c_in[22] ^ c_in[21] ^ c_in[20] ^ c_in[19] ^ c_in[18] ^ c_in[17] ^ c_in[16] ^ c_in[7] ^ c_in[6] ^ c_in[5] ^ c_in[4] ^ c_in[3] ^ c_in[2] ^ c_in[1] ^ c_in[0];
  assign s[4] = c_in[15] ^ c_in[14] ^ c_in[13] ^ c_in[12] ^ c_in[11] ^ c_in[10] ^ c_in[9] ^ c_in[8] ^ c_in[7] ^ c_in[6] ^ c_in[5] ^ c_in[4] ^ c_in[3] ^ c_in[2] ^ c_in[1] ^ c_in[0];
  assign d_out = {
    (c_in[28] ^ (s == 5'd3)),
    (c_in[26] ^ (s == 5'd5)),
    (c_in[25] ^ (s == 5'd6)),
    (c_in[24] ^ (s == 5'd7)),
    (c_in[22] ^ (s == 5'd9)),
    (c_in[21] ^ (s == 5'd10)),
    (c_in[20] ^ (s == 5'd11)),
    (c_in[19] ^ (s == 5'd12)),
    (c_in[18] ^ (s == 5'd13)),
    (c_in[17] ^ (s == 5'd14)),
    (c_in[16] ^ (s == 5'd15)),
    (c_in[14] ^ (s == 5'd17)),
    (c_in[13] ^ (s == 5'd18)),
    (c_in[12] ^ (s == 5'd19)),
    (c_in[11] ^ (s == 5'd20)),
    (c_in[10] ^ (s == 5'd21)),
    (c_in[9] ^ (s == 5'd22)),
    (c_in[8] ^ (s == 5'd23)),
    (c_in[7] ^ (s == 5'd24)),
    (c_in[6] ^ (s == 5'd25)),
    (c_in[5] ^ (s == 5'd26)),
    (c_in[4] ^ (s == 5'd27)),
    (c_in[3] ^ (s == 5'd28)),
    (c_in[2] ^ (s == 5'd29)),
    (c_in[1] ^ (s == 5'd30)),
    (c_in[0] ^ (s == 5'd31))
  };
  assign se = |s;
endmodule
