module unit_ad2b51 (
    input clk,
    input srst,
    input step,
    output reg [7:0] out
);
  wire fb = out[0] ^ out[5] ^ out[6] ^ out[7];
  always @(posedge clk) begin
    if (srst) out <= 8'd178;
    else if (step) out <= {out[6:0], fb};
  end
endmodule
