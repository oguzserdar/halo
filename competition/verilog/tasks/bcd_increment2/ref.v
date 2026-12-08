module bcd_increment2 (
  input  [7:0] bcd,
  output reg [7:0] next,
  output carry
);
  assign carry = (bcd == 8'h99);
  always @* begin
    if (bcd[3:0] != 4'd9)
      next = {bcd[7:4], bcd[3:0] + 4'd1};
    else if (bcd[7:4] != 4'd9)
      next = {bcd[7:4] + 4'd1, 4'd0};
    else
      next = 8'h00;
  end
endmodule
