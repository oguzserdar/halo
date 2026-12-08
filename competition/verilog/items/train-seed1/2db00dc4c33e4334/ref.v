module stage_873c53 (
    input clk,
    input srst_n,
    input capture,
    input step,
    input [2:0] word,
    output bit_out
);
  reg [2:0] r;
  always @(posedge clk) begin
    if (!srst_n) r <= 3'd0;
    else if (capture) r <= word;
    else if (step) r <= {r[1:0], 1'b0};
  end
  assign bit_out = r[2];
endmodule
