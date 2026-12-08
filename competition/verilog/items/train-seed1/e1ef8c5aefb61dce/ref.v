module engine_596db9 (
    input clk,
    input srst,
    input step,
    output reg [3:0] out
);
  wire fb = out[1] ^ out[3];
  always @(posedge clk) begin
    if (srst) out <= 4'd4;
    else if (step) out <= {out[2:0], fb};
  end
endmodule
