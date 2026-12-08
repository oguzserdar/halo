module logic_f2bd83 (
    input [4:0] crc_in,
    input [1:0] data,
    output reg [4:0] crc_out
);
  integer i;
  reg fb;
  always @* begin
    crc_out = crc_in;
    for (i = 0; i < 2; i = i + 1) begin
      fb = crc_out[0] ^ data[i];
      crc_out = {1'b0, crc_out[4:1]};
      if (fb) crc_out = crc_out ^ 5'b10100;
    end
  end
endmodule
