module block_c019f7 (
    input [7:0] crc_in,
    input [2:0] data,
    output reg [7:0] crc_out
);
  integer i;
  reg fb;
  always @* begin
    crc_out = crc_in;
    for (i = 0; i < 3; i = i + 1) begin
      fb = crc_out[0] ^ data[i];
      crc_out = {1'b0, crc_out[7:1]};
      if (fb) crc_out = crc_out ^ 8'b11001010;
    end
  end
endmodule
