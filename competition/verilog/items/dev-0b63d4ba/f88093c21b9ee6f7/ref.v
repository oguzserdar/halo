module block_977c35 (
    input [14:0] c_in,
    output [10:0] d_out,
    output se
);
  wire [3:0] s;
  assign s[0] = c_in[14] ^ c_in[12] ^ c_in[10] ^ c_in[8] ^ c_in[6] ^ c_in[4] ^ c_in[2] ^ c_in[0];
  assign s[1] = c_in[13] ^ c_in[12] ^ c_in[9] ^ c_in[8] ^ c_in[5] ^ c_in[4] ^ c_in[1] ^ c_in[0];
  assign s[2] = c_in[11] ^ c_in[10] ^ c_in[9] ^ c_in[8] ^ c_in[3] ^ c_in[2] ^ c_in[1] ^ c_in[0];
  assign s[3] = c_in[7] ^ c_in[6] ^ c_in[5] ^ c_in[4] ^ c_in[3] ^ c_in[2] ^ c_in[1] ^ c_in[0];
  assign d_out = {
    (c_in[12] ^ (s == 4'd3)),
    (c_in[10] ^ (s == 4'd5)),
    (c_in[9] ^ (s == 4'd6)),
    (c_in[8] ^ (s == 4'd7)),
    (c_in[6] ^ (s == 4'd9)),
    (c_in[5] ^ (s == 4'd10)),
    (c_in[4] ^ (s == 4'd11)),
    (c_in[3] ^ (s == 4'd12)),
    (c_in[2] ^ (s == 4'd13)),
    (c_in[1] ^ (s == 4'd14)),
    (c_in[0] ^ (s == 4'd15))
  };
  assign se = |s;
endmodule
