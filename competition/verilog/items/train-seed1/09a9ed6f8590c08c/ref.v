module logic_b11fc4 (
    input [4:0] crc_in,
    input [3:0] data,
    output reg [4:0] crc_out
);
  integer i;
  reg fb;
  always @* begin
    crc_out = crc_in;
    for (i = 3; i >= 0; i = i - 1) begin
      fb = crc_out[4] ^ data[i];
      crc_out = {crc_out[3:0], 1'b0};
      if (fb) crc_out = crc_out ^ 5'b11101;
    end
  end
endmodule
