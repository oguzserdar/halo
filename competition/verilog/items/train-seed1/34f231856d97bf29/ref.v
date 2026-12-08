module path_c47772 (
    input [6:0] crc_in,
    input [3:0] data,
    output reg [6:0] crc_out
);
  integer i;
  reg fb;
  always @* begin
    crc_out = crc_in;
    for (i = 0; i < 4; i = i + 1) begin
      fb = crc_out[0] ^ data[i];
      crc_out = {1'b0, crc_out[6:1]};
      if (fb) crc_out = crc_out ^ 7'b1001010;
    end
  end
endmodule
