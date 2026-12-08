module engine_9c70d6 (
    input clk,
    input srst_n,
    input capture,
    input step,
    input [6:0] word,
    output bit_out
);
  reg [6:0] r;
  always @(posedge clk) begin
    if (!srst_n) r <= 7'd0;
    else if (capture) r <= word;
    else if (step) r <= {r[5:0], 1'b0};
  end
  assign bit_out = r[6];
endmodule
