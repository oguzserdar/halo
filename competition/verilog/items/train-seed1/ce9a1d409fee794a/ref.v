module engine_1082fd (
    input clk,
    input srst_n,
    input capture,
    input step,
    input [3:0] word,
    output bit_out
);
  reg [3:0] r;
  always @(posedge clk) begin
    if (!srst_n) r <= 4'd0;
    else if (capture) r <= word;
    else if (step) r <= {1'b0, r[3:1]};
  end
  assign bit_out = r[0];
endmodule
