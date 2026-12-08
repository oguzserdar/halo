module core_b71779 (
    input clk,
    input srst,
    input step,
    output reg [7:0] out
);
  always @(posedge clk) begin
    if (srst) out <= 8'd31;
    else if (step) out <= {out[6:0], out[7]} ^ ({8{out[7]}} & 8'b11000000);
  end
endmodule
